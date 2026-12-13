"""Meeting folders and meta.json (FR-08). Shapes in specs/contracts.md."""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import settings

DOWNLOADABLE = [
    "audio.wav",
    "transcript.txt",
    "transcript.srt",
    "transcript.json",
    "summary.md",
    "summary.json",
]

_lock = threading.RLock()
_ID_RE = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{6}$")


class NotFound(Exception):
    pass


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def new_id() -> str:
    return f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"


def meeting_dir(meeting_id: str) -> Path:
    if not _ID_RE.match(meeting_id):
        raise NotFound(meeting_id)
    return settings.meetings_dir / meeting_id


def _write_json(path: Path, data: Any) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def write_json(path: Path, data: Any) -> None:
    with _lock:
        _write_json(path, data)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _with_files(meta: dict, folder: Path) -> dict:
    meta["files"] = [f for f in DOWNLOADABLE if (folder / f).exists()]
    return meta


def create_meeting(original_filename: str, title: str | None) -> tuple[dict, Path]:
    """Create the folder and initial meta. Returns (meta, path to write the source to)."""
    meeting_id = new_id()
    folder = meeting_dir(meeting_id)
    folder.mkdir(parents=True)
    ext = Path(original_filename).suffix.lower() or ".bin"
    if not re.fullmatch(r"\.[a-z0-9]{1,8}", ext):
        ext = ".bin"
    meta = {
        "id": meeting_id,
        "title": (title or Path(original_filename).stem or "Meeting").strip()[:200],
        "original_filename": original_filename,
        "source_file": f"source{ext}",
        "playback_file": None,
        "created_at": now_iso(),
        "status": "queued",
        "stage": None,
        "progress": 0.0,
        "error": None,
        "duration": None,
        "language": None,
        "summary_status": "none",
        "summary_error": None,
    }
    write_json(folder / "meta.json", meta)
    return _with_files(meta, folder), folder / meta["source_file"]


def get_meeting(meeting_id: str) -> dict:
    folder = meeting_dir(meeting_id)
    path = folder / "meta.json"
    if not path.exists():
        raise NotFound(meeting_id)
    with _lock:
        return _with_files(read_json(path), folder)


def update_meeting(meeting_id: str, **changes: Any) -> dict:
    folder = meeting_dir(meeting_id)
    path = folder / "meta.json"
    with _lock:
        if not path.exists():
            raise NotFound(meeting_id)
        meta = read_json(path)
        meta.update(changes)
        meta.pop("files", None)
        _write_json(path, meta)
        return _with_files(meta, folder)


def list_meetings() -> list[dict]:
    out = []
    for folder in settings.meetings_dir.iterdir():
        if (folder / "meta.json").exists():
            try:
                out.append(get_meeting(folder.name))
            except (NotFound, ValueError, OSError):
                continue
    out.sort(key=lambda m: m["created_at"], reverse=True)
    return out


def delete_meeting(meeting_id: str) -> None:
    folder = meeting_dir(meeting_id)
    if not folder.exists():
        raise NotFound(meeting_id)
    with _lock:
        shutil.rmtree(folder, ignore_errors=True)
