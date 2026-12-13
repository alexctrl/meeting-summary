"""Local speech-to-text with faster-whisper (FR-03, ADR-001)."""
from __future__ import annotations

import logging
import os
import sys
import threading
from pathlib import Path
from typing import Callable

from .config import settings
from .storage import now_iso, write_json

log = logging.getLogger("meeting_summary.transcribe")

_model = None
_model_desc = ""
_model_lock = threading.Lock()


def _add_nvidia_dll_dirs() -> None:
    """On Windows, pip-installed CUDA libs (nvidia-cublas-cu12, nvidia-cudnn-cu12) need their bin dirs on the DLL path."""
    if sys.platform != "win32":
        return
    try:
        import nvidia  # type: ignore
    except ImportError:
        return
    for base in getattr(nvidia, "__path__", []):
        for bin_dir in Path(base).glob("*/bin"):
            try:
                os.add_dll_directory(str(bin_dir))
                os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
            except OSError:
                pass


def _candidates() -> list[tuple[str, str]]:
    device, compute = settings.whisper_device, settings.whisper_compute_type
    if device == "auto":
        try:
            import ctranslate2

            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:
            device = "cpu"
    first = (device, compute if compute != "auto" else ("float16" if device == "cuda" else "int8"))
    out = [first]
    if first[0] != "cpu":
        out.append(("cpu", "int8"))
    return out


_MODEL_FILES = ["config.json", "model.bin", "tokenizer.json", "vocabulary.txt", "vocabulary.json",
                "preprocessor_config.json"]


def _model_path(name: str) -> str:
    """Download (or find cached) model files. Falls back to per-file downloads when the
    Hugging Face listing API is rate-limited (HTTP 429), which snapshot downloads depend on."""
    if Path(name).is_dir():
        return name
    from faster_whisper.utils import _MODELS, download_model

    try:
        return download_model(name, local_files_only=True)  # cached: no network round-trips
    except Exception:
        pass
    try:
        return download_model(name)
    except Exception as exc:
        repo = _MODELS.get(name) or (name if "/" in name else None)
        if not repo:
            raise
        log.warning("Snapshot download failed (%s); downloading files individually.", str(exc).splitlines()[0])
        from huggingface_hub import hf_hub_download

        folder = None
        for f in _MODEL_FILES:
            try:
                folder = Path(hf_hub_download(repo, f)).parent
            except Exception:
                if f in ("config.json", "model.bin"):
                    raise
        return str(folder)


def get_model():
    global _model, _model_desc
    with _model_lock:
        if _model is not None:
            return _model
        from faster_whisper import WhisperModel

        _add_nvidia_dll_dirs()
        path = _model_path(settings.whisper_model)
        last_exc: Exception | None = None
        for device, compute in _candidates():
            try:
                log.info("Loading Whisper %s on %s (%s)…", settings.whisper_model, device, compute)
                kwargs = {"cpu_threads": os.cpu_count() or 4} if device == "cpu" else {}
                _model = WhisperModel(path, device=device, compute_type=compute, **kwargs)
                _model_desc = f"{settings.whisper_model} ({device}/{compute})"
                return _model
            except Exception as exc:  # e.g. missing CUDA DLLs → fall back to CPU
                log.warning("Could not load Whisper on %s: %s", device, exc)
                last_exc = exc
        raise RuntimeError(f"Could not load Whisper model: {last_exc}")


def _load_wav(path: Path):
    """Read our 16 kHz mono s16le WAV (media.extract_audio) as float32 — avoids PyAV decoding,
    whose API drifts between versions."""
    import wave

    import numpy as np

    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2 or w.getnchannels() != 1 or w.getframerate() != 16000:
            raise ValueError("audio.wav must be 16 kHz mono 16-bit PCM")
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return pcm.astype(np.float32) / 32768.0


def transcribe(audio: Path, on_progress: Callable[[float], None]) -> dict:
    model = get_model()
    segments_iter, info = model.transcribe(
        _load_wav(audio),
        language=settings.whisper_language,
        language_detection_segments=4,  # vote over the first ~2 min instead of only the first 30 s
        word_timestamps=True,
        vad_filter=True,
        beam_size=5,
        condition_on_previous_text=False,  # fewer repetition loops on long audio
    )
    duration = float(info.duration or 0) or 1.0
    segments = []
    for seg in segments_iter:
        text = seg.text.strip()
        if not text:
            continue
        segments.append({
            "id": len(segments),
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "text": text,
            "words": [
                {"start": round(w.start, 3), "end": round(w.end, 3), "word": w.word,
                 "probability": round(w.probability, 3)}
                for w in (seg.words or [])
            ],
        })
        on_progress(min(seg.end / duration, 1.0))
    on_progress(1.0)
    return {
        "language": info.language,
        "language_probability": round(float(info.language_probability), 3),
        "duration": round(float(info.duration), 3),
        "model": _model_desc or settings.whisper_model,
        "created_at": now_iso(),
        "segments": segments,
    }


def fmt_ts(seconds: float, sep: str = ".") -> str:
    ms = int(round(seconds * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def to_txt(transcript: dict) -> str:
    return "".join(
        f"[{fmt_ts(s['start'])} --> {fmt_ts(s['end'])}] {s['text']}\n" for s in transcript["segments"]
    )


def to_srt(transcript: dict) -> str:
    blocks = [
        f"{i}\n{fmt_ts(s['start'], ',')} --> {fmt_ts(s['end'], ',')}\n{s['text']}\n"
        for i, s in enumerate(transcript["segments"], start=1)
    ]
    return "\n".join(blocks)


def save(transcript: dict, folder: Path) -> None:
    (folder / "transcript.txt").write_text(to_txt(transcript), encoding="utf-8")
    (folder / "transcript.srt").write_text(to_srt(transcript), encoding="utf-8")
    write_json(folder / "transcript.json", transcript)  # written last: marks the step complete
