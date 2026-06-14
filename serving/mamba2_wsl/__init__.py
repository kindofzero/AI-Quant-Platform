"""Autonomous WSL Mamba-2 bridge.

This package is intentionally isolated from the main trading pipeline. The
Windows GUI can start, stop and probe it, but live/backtest logic only uses it
when the dedicated bridge switch is enabled.
"""

