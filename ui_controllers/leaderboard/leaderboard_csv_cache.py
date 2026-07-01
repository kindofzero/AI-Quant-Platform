# -*- coding: utf-8 -*-
"""Shared, thread-safe, mtime-keyed cache for reading the leaderboard CSV.

The same leaderboard table is read independently by several UI code paths
(leaderboard refresh worker, backtest-history loader, top-models ranking,
preset scoreboard).  Each call previously re-read AND re-parsed the whole
file from disk, which blocks the UI thread on the synchronous code paths.

read_leaderboard_csv parses the file once per (path, mtime, size) and serves
a defensive copy on subsequent calls until the file changes on disk.
Returning a copy preserves the previous contract (callers may freely filter
or mutate the returned frame).  Any error or the presence of custom kwargs
falls back to a direct pd.read_csv so behaviour/exceptions are unchanged.
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import pandas as pd

_lock = threading.Lock()
# resolved-path -> ((mtime_ns, size), parsed_frame)
_cache: dict = {}


def _signature(path: Path):
    st = path.stat()
    return (st.st_mtime_ns, st.st_size)


def read_leaderboard_csv(path: Any, **kwargs: Any):
    """Read a CSV with an mtime+size keyed cache; returns a defensive copy.

    Falls back to a plain pd.read_csv when custom kwargs are supplied or when
    the file cannot be stat-ed (so error semantics stay identical).
    """
    p = Path(path)
    if kwargs:
        return pd.read_csv(p, **kwargs)
    try:
        sig = _signature(p)
    except OSError:
        # Missing/unreadable: let pandas raise the same error as before.
        return pd.read_csv(p)
    key = str(p.resolve())
    with _lock:
        entry = _cache.get(key)
        if entry is not None and entry[0] == sig:
            return entry[1].copy()
    # Parse outside the lock so slow IO never serialises other readers.
    frame = pd.read_csv(p)
    with _lock:
        _cache[key] = (sig, frame)
    return frame.copy()


def invalidate(path: Any = None) -> None:
    """Drop cached frame(s).  None clears the whole cache."""
    with _lock:
        if path is None:
            _cache.clear()
        else:
            _cache.pop(str(Path(path).resolve()), None)
