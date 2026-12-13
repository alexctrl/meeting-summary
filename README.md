# Meeting Summary

Drop in a meeting recording, get a **timestamped transcript** and an **AI summary**
in which every point links to the transcript lines it came from, and every
transcript line links to the moment it was spoken in the video.

```
Summary item ──cites──▶ Transcript segment ──timestamp──▶ Video position
```

- 🎬 **Video in** — mp4, mkv, mov, webm, avi… (audio files too)
- 🔊 **Audio extracted** to `audio.wav`
- 📝 **Transcribed locally** with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (`large-v3-turbo`), word-level timestamps, language auto-detected → `transcript.txt` / `.srt` / `.json`
- ✨ **Summarised** with Google **Gemini** (free tier): TL;DR, key points, decisions, action items, open questions, chapters — each citing transcript segments → `summary.md` / `.json`
- 🖥️ **Split-screen UI** — video on the left; *Transcript* and *Summary* tabs on the right. Click a line to jump the video there; click a citation chip to jump to the quoted line.
- 📚 **Library** of past meetings, kept on disk.
- 🚀 **One launcher** starts everything; **closing the page stops the backend**.

Everything is free. Video/audio never leave your computer; only the transcript text is sent to Gemini (and only if you configure a key).

## Quick start

**Requirements:** Python 3.10+, Node.js 20+. ffmpeg on PATH is recommended (a bundled copy is used otherwise).

```bash
git clone https://github.com/alexctrl/meeting-summary.git
cd meeting-summary
```

- **Windows:** double-click `start.bat`
- **macOS/Linux:** `./start.sh`
- or anywhere: `python launch.py`

The first run creates a virtual environment, installs dependencies, builds the web UI and asks for your Gemini key
(get one free at <https://aistudio.google.com/apikey>; you can skip it and still get transcripts).
The first transcription downloads the Whisper model (~1.6 GB) once.

Then drop a recording into the page. Close the tab when you're done — the app shuts itself down.

### Launcher options

| Command | What it does |
|---|---|
| `python launch.py` | normal start (build if needed, open browser) |
| `python launch.py --dev` | backend + Vite dev server with hot reload |
| `python launch.py --no-browser` | don't open a browser tab |
| `python launch.py --keep-alive` | don't stop when the page is closed |

## Configuration

Edit `.env` (created from [.env.example](.env.example)); restart the app after changes.

| Variable | Default | Notes |
|---|---|---|
| `GEMINI_API_KEY` | – | Free key; empty = no summaries |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Falls back to the newest available flash model if unavailable |
| `WHISPER_MODEL` | `large-v3-turbo` | `small` / `medium` are much faster on CPU, slightly less accurate |
| `WHISPER_DEVICE` | `auto` | `cuda` used automatically when an NVIDIA GPU + CUDA libs are present |
| `WHISPER_LANGUAGE` | auto | force e.g. `pt` or `en` |
| `PORT` | `8765` | next free port is used if busy |

Full reference: [specs/contracts.md](specs/contracts.md#configuration-env-at-repo-root).

**Speed:** on a 16-thread CPU, `large-v3-turbo` runs at ~1.7× real time (1 h meeting ≈ 35 min).
With an NVIDIA GPU it is many times faster — install the CUDA libraries into the venv:
`backend/.venv/Scripts/pip install nvidia-cublas-cu12 nvidia-cudnn-cu12` (Windows) and restart.

## Output files

Each meeting lives in `data/meetings/<id>/` and can be downloaded from the UI:

| File | Content |
|---|---|
| `audio.wav` | extracted audio, 16 kHz mono |
| `transcript.txt` | `[00:01:23.450 --> 00:01:27.000] text` per line |
| `transcript.srt` | subtitles |
| `transcript.json` | segments with `id`, `start`, `end`, `text`, word timestamps |
| `summary.md` | readable summary; citations look like `[#12 00:01:23]` (segment id + time) |
| `summary.json` | structured summary; every item has `segment_ids` |

## How it's built

React + TypeScript (Vite) frontend served by a Python FastAPI backend on `127.0.0.1`.
A single worker thread runs ffmpeg → faster-whisper → Gemini. Each open page holds a
Server-Sent-Events connection; when none is left for 5 s the backend exits.

This project follows **spec-driven development** — start with [specs/README.md](specs/README.md):

- [product.md](specs/product.md) — vision & scope
- [requirements.md](specs/requirements.md) — numbered, testable requirements
- [design.md](specs/design.md) — architecture & flows
- [contracts.md](specs/contracts.md) — API, files, JSON schemas
- [decisions.md](specs/decisions.md) — ADRs
- [tasks.md](specs/tasks.md) — progress & backlog

AI agents: read [AGENTS.md](AGENTS.md).

## Troubleshooting

- **"429 Too Many Requests" from huggingface.co** — the anonymous model-listing API is rate limited; the app falls back to direct file downloads automatically. Setting `HF_TOKEN` (free Hugging Face token) in `.env` also helps.
- **Summary failed / 429 from Gemini** — free-tier quota hit; wait a minute and click *Regenerate*.
- **Video doesn't play** — formats other than mp4/webm/mov are converted to a playable MP4 automatically during processing; wait for it to finish.
