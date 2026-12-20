"""Cross-platform ClauseGuard dev supervisor (FastAPI :8001 + Next.js :3001)."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"


def _find_backend_python() -> str:
    win = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
    posix = BACKEND_DIR / ".venv" / "bin" / "python"
    if win.is_file():
        return str(win)
    if posix.is_file():
        return str(posix)
    return sys.executable


def _find_npm() -> str:
    # Check system PATH first, then sibling portable Node if present
    found = shutil.which("npm")
    if found:
        return found
    sibling_node = ROOT.parent / "clipagent" / ".tools" / "node" / "bin" / ("npm.cmd" if os.name == "nt" else "npm")
    if sibling_node.is_file():
        return str(sibling_node)
    raise RuntimeError("npm not found. Install Node.js 20+ and retry.")


def main() -> None:
    py = _find_backend_python()
    npm = _find_npm()
    env = os.environ.copy()
    # Ensure portable Node dir is on PATH if used
    npm_dir = str(Path(npm).parent)
    if npm_dir not in env.get("PATH", ""):
        env["PATH"] = npm_dir + os.pathsep + env.get("PATH", "")

    procs: list[subprocess.Popen] = []
    try:
        print("[ClauseGuard] Starting FastAPI backend on http://127.0.0.1:8001", flush=True)
        procs.append(
            subprocess.Popen(
                [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8001", "--reload"],
                cwd=str(BACKEND_DIR),
                env=env,
            )
        )
        print("[ClauseGuard] Starting Next.js frontend on http://localhost:3001", flush=True)
        procs.append(
            subprocess.Popen(
                [npm, "run", "dev", "--", "-p", "3001"],
                cwd=str(FRONTEND_DIR),
                env=env,
            )
        )

        while True:
            for p in procs:
                if p.poll() is not None:
                    raise RuntimeError(f"Child process exited unexpectedly with code {p.returncode}")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n[ClauseGuard] Stopping servers…", flush=True)
    finally:
        for p in procs:
            if p.poll() is None:
                if os.name == "nt":
                    p.terminate()
                else:
                    p.send_signal(signal.SIGTERM)
        for p in procs:
            try:
                p.wait(timeout=5)
            except Exception:
                p.kill()


if __name__ == "__main__":
    main()
