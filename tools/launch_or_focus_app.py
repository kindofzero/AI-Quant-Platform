from __future__ import annotations

import ctypes
import os
from pathlib import Path
import subprocess
import sys
import time


WINDOW_TITLE = "AI Quant Platform"
SW_SHOWMAXIMIZED = 3
CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008
STARTUP_LOCK_MAX_AGE_SECONDS = 45.0


def _iter_windows() -> list[tuple[int, str]]:
    user32 = ctypes.windll.user32
    windows: list[tuple[int, str]] = []

    enum_proc_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def _callback(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        title = buffer.value.strip()
        if title:
            windows.append((hwnd, title))
        return True

    user32.EnumWindows(enum_proc_type(_callback), 0)
    return windows


def focus_existing_window(title: str = WINDOW_TITLE) -> bool:
    user32 = ctypes.windll.user32
    for hwnd, window_title in _iter_windows():
        if title.lower() not in window_title.lower():
            continue
        user32.ShowWindowAsync(hwnd, SW_SHOWMAXIMIZED)
        time.sleep(0.08)
        user32.SetForegroundWindow(hwnd)
        return True
    return False


def _python_launcher_args(script: Path) -> list[str]:
    executable = Path(sys.executable)
    name = executable.name.lower()
    if name in {"py.exe", "pyw.exe"}:
        return [str(executable), "-3", str(script), "--mode", "ui"]
    return [str(executable), str(script), "--mode", "ui"]


def _startup_lock_path(project_root: Path) -> Path:
    runtime_dir = project_root / "runtime"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    return runtime_dir / "ai_quant_platform_starting.lock"


def _startup_lock_is_fresh(lock_path: Path) -> bool:
    try:
        raw = lock_path.read_text(encoding="utf-8").strip().splitlines()[0]
        started_at = float(raw)
    except Exception:
        return False
    return (time.time() - started_at) < STARTUP_LOCK_MAX_AGE_SECONDS


def _mark_startup_in_progress(project_root: Path) -> bool:
    """Return False when another launch is already warming up the GUI."""
    lock_path = _startup_lock_path(project_root)
    if lock_path.exists() and _startup_lock_is_fresh(lock_path):
        return False
    try:
        lock_path.write_text(f"{time.time():.6f}\nlauncher_pid={os.getpid()}\n", encoding="utf-8")
    except Exception:
        return True
    return True


def main() -> int:
    project_root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    script = project_root / "main.py"
    if not script.exists():
        return 2

    if focus_existing_window():
        return 0
    if not _mark_startup_in_progress(project_root):
        return 0

    env = os.environ.copy()
    env.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
    env.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
    env.setdefault("AUTOGRAPH_VERBOSITY", "0")
    env.setdefault("ABSL_LOG_TO_STDERR", "0")

    subprocess.Popen(
        _python_launcher_args(script),
        cwd=str(project_root),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS,
        close_fds=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
