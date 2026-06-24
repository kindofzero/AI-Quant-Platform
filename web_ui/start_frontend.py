#!/usr/bin/env python3
"""Launch AI Quant Platform Web UI — Frontend dev server."""
import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
npm = "npm.cmd" if sys.platform == "win32" else "npm"
subprocess.run([npm, "run", "dev"], cwd=str(FRONTEND))
