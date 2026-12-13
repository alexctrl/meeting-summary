#!/usr/bin/env python3
"""Meeting Summary — single launcher (FR-11). Standard library only.

    python launch.py            install/build if needed, start, open the browser
    python launch.py --dev      backend + Vite dev server with hot reload
    python launch.py --no-browser

Closing the browser page stops the backend (FR-12), which ends this launcher too.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = BACKEND / ".venv"
IS_WIN = sys.platform == "win32"
VENV_PY = VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")


def say(msg: str) -> None:
    print(f"[meeting-summary] {msg}", flush=True)


def die(msg: str) -> None:
    say(f"ERROR: {msg}")
    sys.exit(1)


def run(cmd: list[str], cwd: Path | None = None, env: dict | None = None) -> None:
    res = subprocess.run(cmd, cwd=cwd, env=env, shell=False)
    if res.returncode != 0:
        die(f"command failed ({res.returncode}): {' '.join(cmd)}")


def npm() -> str:
    exe = shutil.which("npm.cmd" if IS_WIN else "npm") or shutil.which("npm")
    if not exe:
        die("Node.js/npm not found. Install Node.js 20+ from https://nodejs.org and try again.")
    return exe


def file_hash(*paths: Path) -> str:
    h = hashlib.sha256()
    for p in paths:
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()


# ---- steps ---------------------------------------------------------------------------------------

def check_prereqs() -> None:
    if sys.version_info < (3, 10):
        die(f"Python 3.10+ required (found {sys.version.split()[0]}).")
    if not shutil.which("ffmpeg"):
        say("ffmpeg not on PATH — using the bundled imageio-ffmpeg binary instead.")


def ensure_backend() -> None:
    if not VENV_PY.exists():
        say("Creating Python virtual environment (first run)…")
        run([sys.executable, "-m", "venv", str(VENV)])
    stamp = VENV / ".requirements.sha256"
    want = file_hash(BACKEND / "requirements.txt")
    if not stamp.exists() or stamp.read_text().strip() != want:
        say("Installing backend dependencies (first run can take a few minutes)…")
        run([str(VENV_PY), "-m", "pip", "install", "--disable-pip-version-check", "-q", "--upgrade", "pip"])
        run([str(VENV_PY), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r",
             str(BACKEND / "requirements.txt")])
        stamp.write_text(want)


def newest_mtime(paths: list[Path]) -> float:
    latest = 0.0
    for p in paths:
        if p.is_dir():
            for f in p.rglob("*"):
                if f.is_file():
                    latest = max(latest, f.stat().st_mtime)
        elif p.exists():
            latest = max(latest, p.stat().st_mtime)
    return latest


def ensure_frontend(build: bool) -> None:
    stamp = FRONTEND / "node_modules" / ".install.sha256"
    want = file_hash(FRONTEND / "package.json", FRONTEND / "package-lock.json")
    if not stamp.exists() or stamp.read_text().strip() != want:
        say("Installing frontend dependencies…")
        run([npm(), "install", "--no-audit", "--no-fund"], cwd=FRONTEND)
        stamp.write_text(want)
    if not build:
        return
    index = FRONTEND / "dist" / "index.html"
    sources = [FRONTEND / "src", FRONTEND / "index.html", FRONTEND / "vite.config.ts",
               FRONTEND / "tsconfig.json", FRONTEND / "package.json"]
    if not index.exists() or newest_mtime(sources) > index.stat().st_mtime:
        say("Building the web interface…")
        run([npm(), "run", "build"], cwd=FRONTEND)


def ensure_env() -> None:
    env_file = ROOT / ".env"
    if not env_file.exists():
        shutil.copy(ROOT / ".env.example", env_file)
        say("Created .env from .env.example")
    text = env_file.read_text(encoding="utf-8")
    lines = text.splitlines()
    key_line = next((l for l in lines if l.strip().startswith("GEMINI_API_KEY=")), None)
    has_key = bool(key_line and key_line.split("=", 1)[1].strip()) or bool(os.getenv("GEMINI_API_KEY"))
    if has_key or not sys.stdin.isatty():
        if not has_key:
            say("No GEMINI_API_KEY in .env — transcripts work, summaries are disabled.")
        return
    print()
    say("Summaries use Google Gemini's free tier. Get a free key at https://aistudio.google.com/apikey")
    try:
        key = input("[meeting-summary] Paste your Gemini API key (or press Enter to skip): ").strip()
    except EOFError:
        key = ""
    if not key:
        say("Skipped — you can add GEMINI_API_KEY to .env later.")
        return
    if key_line is not None:
        lines = [f"GEMINI_API_KEY={key}" if l is key_line else l for l in lines]
    else:
        lines.append(f"GEMINI_API_KEY={key}")
    env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    say("Saved the key to .env")


def read_port() -> int:
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("PORT="):
                try:
                    return int(line.split("=", 1)[1].strip())
                except ValueError:
                    pass
    return 8765


def free_port(preferred: int) -> int:
    for port in [preferred, *range(preferred + 1, preferred + 50)]:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(url: str, proc: subprocess.Popen, timeout: float = 90) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            die("the backend exited during startup (see the messages above).")
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return
        except OSError:
            time.sleep(0.4)
    die(f"backend did not answer at {url} within {timeout:.0f}s")


def terminate(proc: subprocess.Popen | None) -> None:
    if proc and proc.poll() is None:
        if IS_WIN:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            proc.terminate()
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                proc.kill()


def main() -> None:
    parser = argparse.ArgumentParser(description="Start Meeting Summary")
    parser.add_argument("--dev", action="store_true", help="run the Vite dev server with hot reload")
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    parser.add_argument("--keep-alive", action="store_true", help="don't stop when the page is closed")
    args = parser.parse_args()

    os.chdir(ROOT)
    check_prereqs()
    ensure_backend()
    ensure_frontend(build=not args.dev)
    ensure_env()

    port = free_port(read_port())
    backend_cmd = [str(VENV_PY), str(BACKEND / "server.py"), "--port", str(port)]
    if args.keep_alive:
        backend_cmd.append("--no-auto-shutdown")
    say("Starting backend…")
    backend = subprocess.Popen(backend_cmd, cwd=BACKEND)
    vite = None
    try:
        wait_for(f"http://127.0.0.1:{port}/api/health", backend)
        url = f"http://127.0.0.1:{port}/"
        if args.dev:
            vite_port = free_port(5173)
            env = {**os.environ, "BACKEND_PORT": str(port)}
            vite = subprocess.Popen([npm(), "run", "dev", "--", "--port", str(vite_port), "--strictPort"],
                                    cwd=FRONTEND, env=env)
            url = f"http://127.0.0.1:{vite_port}/"
            time.sleep(2)
        say(f"Meeting Summary is running at {url}")
        say("Close the browser page to stop it (or press Ctrl+C here).")
        if not args.no_browser:
            webbrowser.open(url)
        backend.wait()
        say("Backend stopped. Bye!")
    except KeyboardInterrupt:
        say("Stopping…")
    finally:
        terminate(vite)
        terminate(backend)


if __name__ == "__main__":
    main()
