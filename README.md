# GK Quiz Video Generator

## ▶ Watch the tutorial



https://github.com/user-attachments/assets/e30292a2-2c44-4847-8637-c4e7b302af1a



Generate Hindi GK quiz Shorts/Reels (1080x1920) fully offline: PIL draws
the quiz card, Piper TTS reads the question and options in Hindi, an
8-second timer runs, the correct answer reveals with a bell, and a spoken
CTA end card finishes the video. Zero API cost per video.

## Requirements

- Python 3, Pillow, ffmpeg
- [Piper TTS](https://github.com/rhasspy/piper) with a Hindi voice
  (e.g. `hi_IN-pratham-medium.onnx`); set paths with environment variables:
  `PIPER_BIN`, `PIPER_MODEL`, `PIPER_MODEL_MALE`
- Optional sound files via `BELL_SFX`, `POP_SFX` (skipped if missing)

## Usage

```bash
pip install Pillow
python3 build-quiz-video.py sample-questions.json 0
python3 build-quiz-video.py questions.json --all
```

Questions JSON format: see `sample-questions.json` (5 sample questions).
Years are spoken as years (1960 = उन्नीस सौ साठ), voice/pace rotate per
question block for variety.

## Control it with Muse on WhatsApp

Ask your Muse AI assistant on WhatsApp for new GK questions on a topic,
then let it build the videos with this generator and upload them for you.

## Support

If this tool helps you, consider sponsoring the project on GitHub Sponsors.
Donations keep free tools like this maintained. ❤️

## License

MIT
