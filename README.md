# voice-clone-tts — Muse skill

Clone a voice from one short reference clip and speak any text with it.
Powered by VoxCPM2 via the free public OpenBMB demo on Hugging Face Spaces.
No API key, no local GPU, Python 3 standard library only.
(ffmpeg is optional but recommended — see Notes.)

🎧 **Demo:** [Ganyu reading Zhang Ailing's 《爱》](samples/ganyu-zhang-ailing.mp3)
— generated with the `ganyu` preset from a single 7-second reference line.

## Give it to your Muse

Send your Muse this repo's link and say: "install this skill".
Or copy the folder into your Muse skills directory yourself.

## Quick start (preset voices, works out of the box)

```bash
python3 scripts/voxcpm_say.py --voice ganyu  --text "你好，我是甘雨" --out test.wav
python3 scripts/voxcpm_say.py --voice raiden --text "我是雷电将军" --out test.wav
```

- `ganyu` — 甘雨 (Ganyu, Genshin Impact, CN voice)
- `raiden` — 雷电将军 (Raiden Shogun, Genshin Impact, CN voice)

Reference clips are official game voice lines from the biligame Genshin wiki,
kept short for personal, non-commercial use.

## Use your own voice

Put a clean 3–10 second speech clip at `reference/ref.wav` (no music, no
background noise — clone quality is decided here) and its exact transcript,
character for character, in `reference/prompt.txt`. Then:

```bash
python3 scripts/voxcpm_say.py --text "你好，这是一条测试语音" --out test.wav
```

Or point at any clip directly:

```bash
python3 scripts/voxcpm_say.py --text "要说的话" --out test.wav \
  --ref /path/to/clip.wav --prompt-text "参考音频里一字不差的那句话"
```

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
