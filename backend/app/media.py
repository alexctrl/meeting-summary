"""ffmpeg helpers: audio extraction (FR-02) and playback copy (FR-01 AC3)."""
from __future__ import annotations

import shutil
import subprocess
import sys
import threading
from functools import lru_cache
from pathlib import Path

BROWSER_PLAYABLE = {".mp4", ".m4v", ".webm", ".mov", ".mp3", ".wav", ".m4a", ".ogg", ".oga", ".opus"}

_children: set[subprocess.Popen] = set()
_children_lock = threading.Lock()


class MediaError(Exception):
    pass


@lru_cache(maxsize=1)
def ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # pragma: no cover - depends on environment
        raise MediaError("ffmpeg not found. Install ffmpeg or `pip install imageio-ffmpeg`.") from exc


def _run(args: list[str]) -> None:
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.Popen(
        [ffmpeg_exe(), "-hide_banner", "-nostdin", "-loglevel", "error", "-y", *args],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        creationflags=flags,
    )
    with _children_lock:
        _children.add(proc)
    try:
        _, err = proc.communicate()
    finally:
        with _children_lock:
            _children.discard(proc)
    if proc.returncode != 0:
        msg = err.decode("utf-8", "replace").strip().splitlines()
        raise MediaError(msg[-1] if msg else f"ffmpeg exited with code {proc.returncode}")


def kill_children() -> None:
    with _children_lock:
        for proc in list(_children):
            try:
                proc.kill()
            except OSError:
                pass


def extract_audio(source: Path, out_wav: Path) -> None:
    tmp = out_wav.with_name(out_wav.stem + ".part.wav")
    try:
        _run(["-i", str(source), "-vn", "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(tmp)])
    except MediaError as exc:
        if "matches no streams" in str(exc) or "does not contain any stream" in str(exc):
            raise MediaError("The file has no audio track.") from exc
        raise
    tmp.replace(out_wav)


def needs_playback_copy(source: Path) -> bool:
    return source.suffix.lower() not in BROWSER_PLAYABLE


def make_playback_copy(source: Path, out_mp4: Path) -> None:
    """Remux to MP4 (fast); if codecs aren't MP4-compatible, transcode to H.264/AAC."""
    tmp = out_mp4.with_name(out_mp4.stem + ".part.mp4")
    try:
        _run(["-i", str(source), "-map", "0:v:0?", "-map", "0:a:0?", "-c", "copy",
              "-movflags", "+faststart", str(tmp)])
    except MediaError:
        _run(["-i", str(source), "-map", "0:v:0?", "-map", "0:a:0?",
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
              "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(tmp)])
    tmp.replace(out_mp4)
