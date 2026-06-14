from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ResourceProfile:
    name: str
    catboost_threads: int
    sklearn_jobs: int
    log_max_lines: int
    ui_event_budget_ms: int


def _cpu_count() -> int:
    return max(2, int(os.cpu_count() or 2))


def _threads_for_mode(mode: str) -> int:
    cpus = _cpu_count()
    normalized = (mode or "gui").strip().lower()
    if normalized in {"live", "gui"}:
        return max(1, min(4, cpus // 2))
    if normalized in {"backtest", "research"}:
        return max(2, min(cpus - 1, int(cpus * 0.65)))
    if normalized in {"training", "auto_trainer", "repair"}:
        return max(2, min(cpus - 1, int(cpus * 0.75)))
    if normalized in {"mamba2", "mamba2_wsl"}:
        # Keep CPU room for WSL/GPU data loaders and the Tkinter process.
        return max(2, min(cpus - 2, int(cpus * 0.55)))
    return max(1, min(4, cpus // 2))


def get_resource_profile(mode: str = "gui") -> ResourceProfile:
    normalized = (mode or "gui").strip().lower()
    threads = _threads_for_mode(normalized)
    log_lines = 900 if normalized in {"gui", "live"} else 1800
    event_budget = 10 if normalized in {"gui", "live"} else 12
    return ResourceProfile(
        name=normalized,
        catboost_threads=threads,
        sklearn_jobs=threads,
        log_max_lines=log_lines,
        ui_event_budget_ms=event_budget,
    )


def catboost_thread_count(mode: str = "gui") -> int:
    return get_resource_profile(mode).catboost_threads


def sklearn_n_jobs(mode: str = "gui") -> int:
    return get_resource_profile(mode).sklearn_jobs


def log_max_lines(mode: str = "gui") -> int:
    return get_resource_profile(mode).log_max_lines
