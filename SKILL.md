---
name: voice-clone-tts
description: Clone a voice from a short reference clip and speak any text with it, using VoxCPM2 through the free public OpenBMB demo. Use when the user wants a voice note / spoken audio in a specific person's voice, or wants to swap in a new reference clip to clone a different voice.
---

# Voice Clone TTS (VoxCPM2)

Turn a 3–10 second reference voice clip into a voice that can say anything.

This skill ships **no voice clips and no sample audio**. It is a generic
slot: the user supplies a reference clip of a voice they have the right to
use (their own, or with the speaker's consent). If no clip has been
provided yet, ask the user for one — do not fetch or invent a voice.

## How it works

`scripts/voxcpm_say.py` calls the public VoxCPM2 demo hosted by OpenBMB on
Hugging Face Spaces (no API key, Python 3 stdlib only; ffmpeg optional):

1. uploads the reference clip,
2. submits the text for generation (long text is auto-split into
   sentence chunks, generated piece by piece and joined),
3. downloads the audio with resume support, detects the real format
   (the demo sometimes returns MP3 bytes for a `.wav` request) and fixes
   it — converted via ffmpeg when available, otherwise saved with the
   correct extension. **Always deliver the path printed after `saved:`**,
   which may differ from `--out`.

Failures retry once automatically. If the script still exits with an error,
the free demo is likely busy or down: wait a few minutes and rerun the same
command. Do not loop more than twice.

## Usage

Default slot — clip at `reference/ref.wav`, exact transcript in
`reference/prompt.txt`:

```bash
python3 scripts/voxcpm_say.py --text "要说的话" --out /path/to/output.wav
```

Or point at any clip directly:

```bash
python3 scripts/voxcpm_say.py \
  --text "要说的话" \
  --out /path/to/output.wav \
  --ref /path/to/clip.wav \
  --prompt-text "参考音频里一字不差的那句话" \
  --mode ultimate
```

- `--mode ultimate` (default): high-fidelity clone. `--prompt-text` MUST be the
  exact transcript of the reference clip, character for character. The script
  refuses to run without it rather than silently producing a poor clone.
- `--mode control`: style-guided generation (`--control "语气描述"`). No prompt
  text needed, but the timbre match is noticeably weaker. Only use when the
  transcript is unknown.

## Writing text for the voice

- Punctuation is prosody: commas and full stops become pauses. Write the
  text the way it should sound read aloud; add punctuation to run-on text.
- Long passages are fine — chunking is automatic. One generation run takes
  roughly 15–60 seconds depending on length and demo queue.
- Numbers, dates and mixed English may be read unpredictably; spell them
  out the way they should be spoken when it matters.

## Swapping in a new voice

1. Put the new clip at `reference/ref.wav` (3–10 s, clean speech, no music,
   no background noise — quality of the clone is decided here).
2. Replace `reference/prompt.txt` with the clip's exact transcript
   (the shipped placeholder text is rejected by the script).
3. Run with no `--voice`/`--ref` flags. Nothing else changes.

To keep several voices, create your own packs at
`voices/<name>/ref.wav` + `prompt.txt` and call `--voice <name>`.
No packs are bundled; every voice is one the user put in.

## Notes and limits

- Depends on a free public demo: it can be slow, queued, or briefly
  unavailable. One automatic retry is built in.
- The script validates inputs up front (unknown voice pack, missing clip,
  missing transcript) and explains what to fix instead of crashing.
- Only clone voices you have the right to use (your own, or with the
  speaker's consent).
