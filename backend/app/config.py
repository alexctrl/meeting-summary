"""Settings from `.env` / environment. See specs/contracts.md → Configuration."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = ROOT / "frontend" / "dist"

load_dotenv(ROOT / ".env")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # Windows without developer mode


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_model: str
    whisper_model: str
    whisper_device: str
    whisper_compute_type: str
    whisper_language: str | None
    port: int
    data_dir: Path
    auto_shutdown: bool
    shutdown_grace: float = 5.0

    @property
    def meetings_dir(self) -> Path:
        return self.data_dir / "meetings"


def load_settings() -> Settings:
    data_dir = Path(_env("MS_DATA_DIR") or ROOT / "data")
    if not data_dir.is_absolute():
        data_dir = ROOT / data_dir
    return Settings(
        gemini_api_key=_env("GEMINI_API_KEY"),
        gemini_model=_env("GEMINI_MODEL") or "gemini-2.5-flash",
        whisper_model=_env("WHISPER_MODEL") or "large-v3-turbo",
        whisper_device=(_env("WHISPER_DEVICE") or "auto").lower(),
        whisper_compute_type=(_env("WHISPER_COMPUTE_TYPE") or "auto").lower(),
        whisper_language=_env("WHISPER_LANGUAGE") or None,
        port=int(_env("PORT") or 8765),
        data_dir=data_dir,
        auto_shutdown=_env("MS_NO_AUTO_SHUTDOWN") not in ("1", "true", "yes"),
    )


settings = load_settings()
settings.meetings_dir.mkdir(parents=True, exist_ok=True)
