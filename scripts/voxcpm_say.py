#!/usr/bin/env python3
"""VoxCPM2 voice-clone TTS via the public OpenBMB Gradio demo.

Usage:
  python3 voxcpm_say.py --text "要说的话" --out out.wav --voice <your-pack>
  python3 voxcpm_say.py --text "要说的话" --out out.wav \
      [--ref reference/ref.wav] [--prompt-text "参考音频里说的那句话"] \
      [--mode ultimate|control] [--control "语气描述"]

- ultimate: high-fidelity clone, needs --prompt-text = exact transcript of the reference clip.
- control:  style-guided clone, --prompt-text not needed, timbre is weaker.

Long text is split into sentence chunks, generated piece by piece and joined.
The demo sometimes returns MP3 bytes even for a .wav request; the real format
is detected and fixed (converted with ffmpeg when available, otherwise the
file is saved with the correct extension and the actual path is printed).

Requires only Python 3 stdlib. ffmpeg is optional but recommended.
Network access to huggingface.co Spaces is required.
"""
import argparse, http.client, io, json, os, re, shutil, subprocess, sys
import tempfile, time, urllib.request, uuid, wave

BASE = "https://openbmb-voxcpm-demo.hf.space"
CHUNK_LIMIT = 120  # characters per generation chunk


def die(msg):
    print("error:", msg, file=sys.stderr)
    sys.exit(2)


def opener():
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()


def sniff_format(data):
    if data[:4] == b"RIFF":
        return "wav"
    if data[:3] == b"ID3" or (len(data) > 1 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return "mp3"
    if data[:4] == b"OggS":
        return "ogg"
    if data[:4] == b"fLaC":
        return "flac"
    return "bin"


def split_text(text, limit=CHUNK_LIMIT):
    """Split into sentence-sized chunks of at most `limit` characters."""
    parts = re.split(r"(?<=[。！？!?…；;\n])", text)
    chunks, cur = [], ""
    for p in parts:
        p = p.strip()
        if not p:
            continue
        while len(p) > limit:  # one very long sentence: hard-split at commas
            cut = max(p.rfind(c, 0, limit) for c in "，,、")
            cut = cut + 1 if cut > limit // 2 else limit
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(p[:cut])
            p = p[cut:]
        if len(cur) + len(p) <= limit:
            cur += p
        else:
            chunks.append(cur)
            cur = p
    if cur:
        chunks.append(cur)
    return chunks or [text]


def upload_ref(op, ref):
    with open(ref, "rb") as f:
        data = f.read()
    boundary = "----vox" + uuid.uuid4().hex
    body = (("--%s\r\n" % boundary).encode()
            + b'Content-Disposition: form-data; name="files"; filename="ref.wav"\r\n'
              b"Content-Type: audio/wav\r\n\r\n"
            + data + b"\r\n" + ("--%s--\r\n" % boundary).encode())
    req = urllib.request.Request(
        BASE + "/gradio_api/upload", data=body,
        headers={"Content-Type": "multipart/form-data; boundary=" + boundary})
    return json.load(op.open(req, timeout=120))[0]


def download(op, url):
    """Resumable download; the demo's file endpoint can drop mid-transfer."""
    buf, total = bytearray(), None
    while total is None or len(buf) < total:
        req = urllib.request.Request(
            url, headers={"Range": "bytes=%d-" % len(buf)} if buf else {})
        try:
            with op.open(req, timeout=300) as r:
                cr = r.headers.get("Content-Range")
                if cr and "/" in cr:
                    total = int(cr.rsplit("/", 1)[1])
                elif r.headers.get("Content-Length"):
                    total = len(buf) + int(r.headers["Content-Length"])
                while True:
                    chunk = r.read(65536)
                    if not chunk:
                        break
                    buf += chunk
        except http.client.IncompleteRead as e:
            if e.partial:
                buf += e.partial
        except Exception:
            if total is not None and len(buf) >= total:
                break
            raise
    return bytes(buf)


def generate_once(op, text, control, ref_path, use_prompt, prompt_text):
    payload = {"data": [text, control,
                        {"path": ref_path, "meta": {"_type": "gradio.FileData"}},
                        use_prompt, prompt_text if use_prompt else "", 2.0, False, True]}
    req = urllib.request.Request(
        BASE + "/gradio_api/call/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    event_id = json.load(op.open(req, timeout=120))["event_id"]

    req = urllib.request.Request(BASE + "/gradio_api/call/generate/" + event_id)
    result, error = None, None
    event = ""
    for raw in op.open(req, timeout=600):
        line = raw.decode("utf-8", "replace").strip()
        if line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            try:
                d = json.loads(line[5:])
            except Exception:
                continue
            if event == "error":
                error = d
            elif isinstance(d, list) and d:
                result = d
    if error is not None:
        raise RuntimeError("demo returned an error: %s" % (error,))
    if not result:
        raise RuntimeError("demo finished without audio (queue dropped or timed out)")
    url = result[0].get("url") or (BASE + "/gradio_api/file=" + result[0]["path"])
    return download(op, url)


def generate(op, text, control, ref_path, use_prompt, prompt_text):
    last = None
    for attempt in (1, 2):
        try:
            return generate_once(op, text, control, ref_path, use_prompt, prompt_text)
        except Exception as e:
            last = e
            if attempt == 1:
                print("attempt 1 failed (%s); waiting 20s and retrying once…" % e,
                      file=sys.stderr)
                time.sleep(20)
    raise RuntimeError("generation failed after 2 attempts: %s\n"
                       "The free public demo may be busy or down; wait a few "
                       "minutes and run the same command again." % last)


def to_wav(data):
    """Return normalized 44.1kHz wav bytes. None if conversion is impossible.

    With ffmpeg present every chunk is re-encoded, so sample rates always
    match when joining. Without it, only already-wav data passes through.
    """
    if shutil.which("ffmpeg"):
        # write to a temp file, not a pipe: piped wav gets placeholder
        # 0xFFFFFFFF sizes in the header that strict players reject
        fd, tmp = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            p = subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", "pipe:0", "-ar", "44100", tmp],
                input=data, capture_output=True)
            if p.returncode == 0:
                with open(tmp, "rb") as f:
                    out = f.read()
                if out[:4] == b"RIFF":
                    return out
        finally:
            os.unlink(tmp)
    return data if sniff_format(data) == "wav" else None


def join_wavs(wavs, gap_s=0.25):
    out = io.BytesIO()
    writer = None
    fmt = None
    for data in wavs:
        with wave.open(io.BytesIO(data), "rb") as r:
            # take format fields only: streamed wavs often carry a bogus
            # 0xFFFFFFFF frame count that breaks the writer's header
            cur = (r.getnchannels(), r.getsampwidth(), r.getframerate())
            frames = r.readframes(r.getnframes())
        if writer is None:
            fmt = cur
            writer = wave.open(out, "wb")
            writer.setnchannels(fmt[0])
            writer.setsampwidth(fmt[1])
            writer.setframerate(fmt[2])
        elif cur != fmt:
            writer.close()
            raise RuntimeError(
                "chunks have mismatched audio formats %s vs %s and ffmpeg is "
                "unavailable to normalize them. Install ffmpeg and retry."
                % (fmt, cur))
        else:
            silence = b"\x00" * int(fmt[2] * gap_s) * fmt[0] * fmt[1]
            writer.writeframes(silence)
        writer.writeframes(frames)
    if writer:
        writer.close()
    return out.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="", help="your own voice pack name under voices/<name>/ (none are bundled)")
    ap.add_argument("--ref", default="")
    ap.add_argument("--prompt-text", default="")
    ap.add_argument("--mode", choices=["ultimate", "control"], default="ultimate")
    ap.add_argument("--control", default="")
    a = ap.parse_args()
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

    # ---- resolve and validate inputs, with messages a human can act on ----
    if a.voice:
        vdir = os.path.join(root, "voices", a.voice)
        if not os.path.isdir(vdir):
            packs = sorted(os.listdir(os.path.join(root, "voices"))) \
                if os.path.isdir(os.path.join(root, "voices")) else []
            die("voice pack %r not found. Available packs: %s"
                % (a.voice, ", ".join(packs) or "(none)"))
        if not a.ref:
            a.ref = os.path.join(vdir, "ref.wav")
        if not a.prompt_text and os.path.exists(os.path.join(vdir, "prompt.txt")):
            a.prompt_text = open(os.path.join(vdir, "prompt.txt"), encoding="utf-8").read().strip()
    if not a.ref:
        a.ref = os.path.join(root, "reference", "ref.wav")
        # prompt.txt fallback only belongs to the default reference clip;
        # never pair it with some other --ref the user pointed at
        if not a.prompt_text and os.path.exists(os.path.join(root, "reference", "prompt.txt")):
            a.prompt_text = open(os.path.join(root, "reference", "prompt.txt"), encoding="utf-8").read().strip()
    if "把参考音频的原话写在这里" in a.prompt_text:
        a.prompt_text = ""  # shipped placeholder, not a real transcript
    if not os.path.isfile(a.ref):
        die("reference clip not found: %s\nPut a clean 3-10s speech clip there, "
            "pass --ref <file>, or use your own pack with --voice <name>." % a.ref)
    if not a.ref.lower().endswith(".wav"):
        print("warning: reference clip is not .wav; convert it first if cloning fails.",
              file=sys.stderr)
    else:
        try:
            with wave.open(a.ref, "rb") as w:
                secs = w.getnframes() / w.getframerate()
            if secs < 2 or secs > 15:
                print("warning: reference clip is %.1fs; 3-10s of clean speech "
                      "clones best." % secs, file=sys.stderr)
        except Exception:
            print("warning: could not read reference clip as wav.", file=sys.stderr)
    if a.mode == "ultimate" and not a.prompt_text:
        die("ultimate mode needs --prompt-text with the exact transcript of the "
            "reference clip (or a prompt.txt next to it). "
            "Use --mode control if you don't know the transcript; timbre will be weaker.")
    if not a.text.strip():
        die("--text is empty.")

    op = opener()
    try:
        ref_path = upload_ref(op, a.ref)
    except Exception as e:
        die("could not upload the reference clip (%s). The free public demo may "
            "be down; check your network and retry in a few minutes." % e)

    chunks = split_text(a.text.strip())
    if len(chunks) > 1:
        print("text split into %d chunks" % len(chunks), file=sys.stderr)
    audios = []
    for i, chunk in enumerate(chunks, 1):
        try:
            audios.append(generate(op, chunk, a.control, ref_path,
                                   a.mode == "ultimate", a.prompt_text))
        except RuntimeError as e:
            die(str(e))
        if len(chunks) > 1:
            print("chunk %d/%d done" % (i, len(chunks)), file=sys.stderr)

    # ---- assemble output in a format that matches its name ----
    out = a.out
    if len(audios) == 1:
        data = audios[0]
        fmt = sniff_format(data)
        want = os.path.splitext(out)[1].lstrip(".").lower()
        if want == "wav":
            # normalize through ffmpeg when present: fixes both wrong-format
            # bytes and placeholder header sizes in streamed wavs
            converted = to_wav(data)
            if converted:
                data = converted
            elif fmt != "wav":
                out = os.path.splitext(out)[0] + "." + fmt
                print("note: demo returned %s and ffmpeg is unavailable; "
                      "saved as %s instead." % (fmt, out), file=sys.stderr)
    else:
        wavs = [to_wav(d) for d in audios]
        if all(wavs):
            try:
                data = join_wavs(wavs)
            except RuntimeError as e:
                die(str(e))
            if not out.lower().endswith(".wav"):
                out = os.path.splitext(out)[0] + ".wav"
        elif all(sniff_format(d) == "mp3" for d in audios):
            data = b"".join(audios)  # mp3 frames concatenate cleanly
            out = os.path.splitext(out)[0] + ".mp3"
            print("note: ffmpeg unavailable; joined chunks as mp3: %s" % out,
                  file=sys.stderr)
        else:
            die("chunks came back in mixed formats and ffmpeg is unavailable to "
                "join them. Install ffmpeg and retry.")

    with open(out, "wb") as f:
        f.write(data)
    print("saved:", out, len(data))


if __name__ == "__main__":
    main()
