# voice-clone-tts — Muse skill

Clone a voice from one short reference clip and speak any text with it.
Powered by VoxCPM2 via the free public OpenBMB demo on Hugging Face Spaces.
No API key, no local GPU, Python 3 standard library only.

## Give it to your Muse

Send your Muse this repo's link and say: "install this skill".
Or copy the folder into your Muse skills directory yourself.

## Quick start

```bash
python3 scripts/voxcpm_say.py \
  --text "你好，这是一条测试语音" \
  --out test.wav \
  --ref reference/ref.wav \
  --prompt-text "参考音频里一字不差的那句话"
```

## Preset voices

```bash
python3 scripts/voxcpm_say.py --voice ganyu  --text "你好，我是甘雨" --out test.wav
python3 scripts/voxcpm_say.py --voice raiden --text "我是雷电将军" --out test.wav
```

## Use your own voice

Replace `reference/ref.wav` with any clean 3–10 second speech clip and put its
exact transcript in `reference/prompt.txt`. Done — the skill now speaks in that voice.

## How it works

See `SKILL.md`. Only clone voices you have the right to use.
