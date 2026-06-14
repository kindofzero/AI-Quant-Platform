"""Tests for portable path resolution (audit finding C7).

Hardcoded ``D:\\MT5_robot\\...`` defaults were replaced with env-var-first,
repo-relative resolution. These tests confirm the env overrides take effect and
the defaults still point at the expected install layout leaves.

Lightweight (only imports ``config``).
"""
from __future__ import annotations

import os

from config import AppConfig


def test_env_override_terminal_path(monkeypatch):
    monkeypatch.setenv("MT5_TERMINAL_PATH", os.path.join("X:", "custom", "terminal64.exe"))
    assert AppConfig().terminal_path == os.path.join("X:", "custom", "terminal64.exe")


def test_env_override_password_file(monkeypatch):
    monkeypatch.setenv("MT5_PASSWORD_FILE", os.path.join("X:", "secrets", "pw.txt"))
    assert AppConfig().password_file == os.path.join("X:", "secrets", "pw.txt")


def test_env_override_external_model_env_root(monkeypatch):
    monkeypatch.setenv("MT5_EXTERNAL_MODEL_ENV_ROOT", os.path.join("X:", "envs"))
    assert AppConfig().external_model_env_root == os.path.join("X:", "envs")


def test_defaults_point_at_expected_layout(monkeypatch):
    # No env overrides -> repo-relative resolution under the MT5 robot root.
    for var in ("MT5_TERMINAL_PATH", "MT5_PASSWORD_FILE", "MT5_EXTERNAL_MODEL_ENV_ROOT"):
        monkeypatch.delenv(var, raising=False)
    cfg = AppConfig()
    assert cfg.terminal_path.endswith("terminal64.exe")
    assert "FPMarketsPortable" in cfg.terminal_path
    assert cfg.password_file.endswith("password.txt")
    assert cfg.external_model_env_root.endswith(".model_envs")
