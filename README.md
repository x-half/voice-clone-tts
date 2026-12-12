# voice-clone-tts — Muse skill

Clone a voice from one short reference clip and speak any text with it.
Powered by VoxCPM2 via the free public OpenBMB demo on Hugging Face Spaces.
No API key, no local GPU, Python 3 standard library only.
(ffmpeg is optional but recommended — see Notes.)

This repo ships **no voice clips and no sample audio**. It is a generic
slot: you bring a reference clip of a voice you have the right to use
(your own, or with the speaker's consent), drop it in, and generate.

## Give it to your Muse

Send your Muse this repo's link and say: "install this skill".
Or copy the folder into your Muse skills directory yourself.

## Quick start

1. Put a clean 3–10 second speech clip at `reference/ref.wav`
   (no music, no background noise — clone quality is decided here).
2. Put its exact transcript, character for character, in
   `reference/prompt.txt`.
3. Generate:

```bash
python3 scripts/voxcpm_say.py --text "你好，这是一条测试语音" --out test.wav
```

Or point at any clip directly, without touching the slot:

```bash
python3 scripts/voxcpm_say.py --text "要说的话" --out test.wav \
  --ref /path/to/clip.wav --prompt-text "参考音频里一字不差的那句话"
```

Want several voices? Make your own packs: `voices/<name>/ref.wav` plus
`voices/<name>/prompt.txt`, then call `--voice <name>`. No packs are
bundled — every voice in there is one you put in yourself.

## Notes

- **Long text is fine.** Anything longer than ~120 characters is split at
  sentence boundaries, generated piece by piece and joined with short pauses.
- **Punctuation is prosody.** Commas and full stops become pauses; write the
  text the way it should be read aloud.
- **Output format is fixed for you.** The demo sometimes returns MP3 bytes
  even when you asked for `.wav`; the script detects the real format and
  converts it with ffmpeg when available, otherwise saves with the correct
  extension and prints the actual path. Always trust the printed `saved:` path.
- **It's a free public demo.** It can be slow, queued, or briefly down.
  The script retries once automatically; if it still fails, wait a few
  minutes and run the same command again.
- `--mode control` clones from a style description instead of a transcript,
  but the timbre match is noticeably weaker. Default `ultimate` mode needs
  the exact transcript of the reference clip.
- Only clone voices you have the right to use (your own, or with the
  speaker's consent).

## How it works

See `SKILL.md`.
