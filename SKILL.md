---
name: voice-clone-tts
description: Clone a voice from a short reference clip and speak any text with it, using VoxCPM2 through the free public OpenBMB demo. Use when the user wants a voice note / spoken audio in a specific person's voice, or wants to swap in a new reference clip to clone a different voice.
---

# Voice Clone TTS (VoxCPM2)

Turn a 3–10 second reference voice clip into a voice that can say anything.

## How it works

`scripts/voxcpm_say.py` calls the public VoxCPM2 demo hosted by OpenBMB on
Hugging Face Spaces (no API key, Python 3 stdlib only):

1. uploads the reference clip,
2. submits the text for generation,
3. downloads the resulting wav (with resume support — the file endpoint can drop mid-transfer).

## Usage

```bash
python3 scripts/voxcpm_say.py \
  --text "要说的话" \
  --out /path/to/output.wav \
  --ref reference/ref.wav \
  --prompt-text "参考音频里一字不差的那句话" \
  --mode ultimate
```

- `--mode ultimate` (default): high-fidelity clone. `--prompt-text` MUST be the
  exact transcript of the reference clip, character for character.
- `--mode control`: style-guided generation. No prompt text needed, but the
  timbre match is noticeably weaker. Only use when the transcript is unknown.

## Preset voice packs

`voices/<name>/` holds a preset pack (`ref.wav` + `prompt.txt`). Run with
`--voice <name>` and the pack is loaded automatically:

- `ganyu` — 甘雨 (Ganyu, Genshin Impact, CN voice)
- `raiden` — 雷电将军 (Raiden Shogun, Genshin Impact, CN voice)

Reference clips are official game voice lines from the biligame Genshin wiki,
kept short for personal, non-commercial use.

## Swapping in a new voice

1. Put the new clip at `reference/ref.wav` (3–10 s, clean speech, no music,
   no background noise — quality of the clone is decided here).
2. Update `reference/prompt.txt` with the clip's exact transcript.
3. Run the same command. Nothing else changes.

## Notes and limits

- Depends on a free public demo: it can be slow or briefly unavailable.
  If a run returns NO RESULT, wait a minute and retry once.
- The generated audio is a wav; convert with ffmpeg if the target app wants mp3/ogg.
- Only clone voices you have the right to use (your own, or with the speaker's consent).
