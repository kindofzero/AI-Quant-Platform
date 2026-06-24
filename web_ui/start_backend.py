#!/usr/bin/env python3
"""Launch AI Quant Platform Web UI — Backend."""
import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.stderr.write(f"Starting backend from {BACKEND}\n")
subprocess.run(
    [sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8899", "--reload"],
    cwd=str(BACKEND),
)
