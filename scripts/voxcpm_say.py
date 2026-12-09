#!/usr/bin/env python3
"""VoxCPM2 voice-clone TTS via the public OpenBMB Gradio demo.

Usage:
  python3 voxcpm_say.py --text "要说的话" --out out.wav \
      [--ref reference/ref.wav] [--prompt-text "参考音频里说的那句话"] \
      [--mode ultimate|control] [--control "语气描述"]

- ultimate: high-fidelity clone, needs --prompt-text = exact transcript of the reference clip.
- control:  style-guided clone, --prompt-text not needed, timbre is weaker.
Requires only Python 3 stdlib. Network access to huggingface.co Spaces is required.
"""
import argparse, http.client, json, os, sys, urllib.request, uuid

BASE = "https://openbmb-voxcpm-demo.hf.space"

def opener():
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if proxy:
        return urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="", help="preset voice pack name under voices/<name>/")
    ap.add_argument("--ref", default="")
    ap.add_argument("--prompt-text", default="")
    ap.add_argument("--mode", choices=["ultimate", "control"], default="ultimate")
    ap.add_argument("--control", default="")
    a = ap.parse_args()
    root = os.path.join(os.path.dirname(__file__), "..")
    if a.voice:
        vdir = os.path.join(root, "voices", a.voice)
        if not a.ref:
            a.ref = os.path.join(vdir, "ref.wav")
        if not a.prompt_text and os.path.exists(os.path.join(vdir, "prompt.txt")):
            a.prompt_text = open(os.path.join(vdir, "prompt.txt"), encoding="utf-8").read().strip()
    if not a.ref:
        a.ref = os.path.join(root, "reference", "ref.wav")
    if not a.prompt_text and os.path.exists(os.path.join(root, "reference", "prompt.txt")):
        a.prompt_text = open(os.path.join(root, "reference", "prompt.txt"), encoding="utf-8").read().strip()
    op = opener()

    with open(a.ref, "rb") as f:
        data = f.read()
    boundary = "----vox" + uuid.uuid4().hex
    body = (("--%s\r\n" % boundary).encode()
            + b'Content-Disposition: form-data; name="files"; filename="ref.wav"\r\nContent-Type: audio/wav\r\n\r\n'
            + data + b"\r\n" + ("--%s--\r\n" % boundary).encode())
    req = urllib.request.Request(BASE + "/gradio_api/upload", data=body,
                                 headers={"Content-Type": "multipart/form-data; boundary=" + boundary})
    ref_path = json.load(op.open(req, timeout=120))[0]

    use_prompt = (a.mode == "ultimate")
    payload = {"data": [a.text, a.control, {"path": ref_path, "meta": {"_type": "gradio.FileData"}},
                        use_prompt, a.prompt_text if use_prompt else "", 2.0, False, True]}
    req = urllib.request.Request(BASE + "/gradio_api/call/generate",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    event_id = json.load(op.open(req, timeout=120))["event_id"]

    req = urllib.request.Request(BASE + "/gradio_api/call/generate/" + event_id)
    result = None
    for raw in op.open(req, timeout=600):
        line = raw.decode("utf-8", "replace").strip()
        if line.startswith("data:"):
            try:
                d = json.loads(line[5:])
            except Exception:
                continue
            if isinstance(d, list) and d:
                result = d
    if not result:
        print("NO RESULT", file=sys.stderr); sys.exit(1)
    url = result[0].get("url") or (BASE + "/gradio_api/file=" + result[0]["path"])

    # resumable download: the demo's file endpoint can drop mid-transfer
    have, total = 0, None
    with open(a.out, "wb") as f:
        while total is None or have < total:
            req = urllib.request.Request(url, headers={"Range": "bytes=%d-" % have} if have else {})
            try:
                with op.open(req, timeout=300) as r:
                    cr = r.headers.get("Content-Range")
                    if cr and "/" in cr:
                        total = int(cr.rsplit("/", 1)[1])
                    elif r.headers.get("Content-Length"):
                        total = have + int(r.headers["Content-Length"])
                    while True:
                        chunk = r.read(65536)
                        if not chunk:
                            break
                        f.write(chunk); have += len(chunk)
            except http.client.IncompleteRead as e:
                if e.partial:
                    f.write(e.partial); have += len(e.partial)
            except Exception:
                if total is not None and have >= total:
                    break
                raise
    print("saved:", a.out, have)

if __name__ == "__main__":
    main()
