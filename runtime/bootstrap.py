from __future__ import annotations

from datetime import datetime
import faulthandler
import os
from pathlib import Path
import sys


_NATIVE_CRASH_LOG_HANDLE = None
_SINGLE_INSTANCE_MUTEX_HANDLE = None


def setup_environment(root_dir: str | Path) -> None:
    """Configure process-level runtime settings before heavy imports."""
    root = Path(root_dir)

    # Native numeric libraries can crash pythonw.exe without raising a Python
    # exception. Keep GUI thread pools conservative and preserve crash traces.
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")
    os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
    os.environ.setdefault("PYTHONFAULTHANDLER", "1")

    # Keep TensorFlow/absl backend noise out of popup consoles on Windows.
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
    os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
    os.environ.setdefault("AUTOGRAPH_VERBOSITY", "0")
    os.environ.setdefault("ABSL_LOG_TO_STDERR", "0")

    enable_native_crash_log(root)


def enable_native_crash_log(root_dir: str | Path) -> None:
    global _NATIVE_CRASH_LOG_HANDLE
    if _NATIVE_CRASH_LOG_HANDLE is not None:
        return
    try:
        log_dir = Path(root_dir) / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        _NATIVE_CRASH_LOG_HANDLE = open(
            log_dir / "native_crash.log",
            "a",
            encoding="utf-8",
            buffering=1,
        )
        _NATIVE_CRASH_LOG_HANDLE.write(f"\n--- process start {datetime.now().isoformat(timespec='seconds')} ---\n")
        faulthandler.enable(file=_NATIVE_CRASH_LOG_HANDLE, all_threads=True)
    except Exception:
        # Logging is not configured yet; do not block startup because diagnostics failed.
        _NATIVE_CRASH_LOG_HANDLE = None


def acquire_ui_single_instance_mutex() -> bool:
    """Return False when another AI Quant Platform GUI is already starting/running."""
    global _SINGLE_INSTANCE_MUTEX_HANDLE
    if not sys.platform.startswith("win"):
        return True
    try:
        import ctypes

        error_already_exists = 183
        handle = ctypes.windll.kernel32.CreateMutexW(None, False, "Global\\AIQuantPlatform_MainGUI")
        if not handle:
            return True
        _SINGLE_INSTANCE_MUTEX_HANDLE = handle
        return ctypes.windll.kernel32.GetLastError() != error_already_exists
    except Exception:
        # Never block app startup if the OS mutex API is unavailable.
        return True
