from __future__ import annotations
import asyncio
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import settings
from .schemas import TrainingStatus
from .ws_manager import manager


class TrainingRunner:
    def __init__(self) -> None:
        self.status = TrainingStatus()
        self._process: subprocess.Popen | None = None
        self._task: asyncio.Task | None = None

    def is_running(self) -> bool:
        return self.status.status == "running" and self._process is not None and self._process.poll() is None

    async def start(self, request: dict[str, Any]) -> TrainingStatus:
        if self.is_running():
            self.status.error = "Training already in progress"
            return self.status
        args = [
            settings.python_exe,
            str(settings.main_script),
            "train",
            "--symbol", request.get("symbol", "XAUUSD"),
            "--timeframe", request.get("timeframe", "M15"),
        ]
        if request.get("training_start_date"):
            args.extend(["--training-start-date", request["training_start_date"]])
        if request.get("training_end_date"):
            args.extend(["--training-end-date", request["training_end_date"]])
        self.status = TrainingStatus(
            status="running",
            symbol=request.get("symbol", "XAUUSD"),
            timeframe=request.get("timeframe", "M15"),
            started_at=datetime.now().isoformat(),
        )
        await manager.broadcast("status", "Training started", {"status": "running"})
        self._task = asyncio.create_task(self._run_process(args))
        return self.status

    async def _run_process(self, args: list[str]) -> None:
        try:
            self._process = subprocess.Popen(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                cwd=str(settings.project_root),
            )
            assert self._process.stdout is not None
            for line in self._process.stdout:
                line = line.rstrip("\n\r")
                if not line:
                    continue
                await manager.broadcast("log", line)
                low = line.lower()
                if "training" in low or "epoch" in low or "split" in low:
                    self.status.current_step = line[:120]
                if "%" in line:
                    try:
                        pct = float(line.split("%")[0].split()[-1])
                        self.status.progress_pct = min(pct, 100.0)
                        await manager.broadcast("progress", f"{pct:.0f}%", {"pct": pct})
                    except (ValueError, IndexError):
                        pass
            self._process.wait()
            self.status.exit_code = self._process.returncode
            self.status.finished_at = datetime.now().isoformat()
            if self._process.returncode == 0:
                self.status.status = "completed"
                await manager.broadcast("complete", "Training completed")
            else:
                self.status.status = "failed"
                self.status.error = f"Exit code {self._process.returncode}"
                await manager.broadcast("error", self.status.error)
        except asyncio.CancelledError:
            if self._process and self._process.poll() is None:
                self._process.terminate()
            self.status.status = "failed"
            self.status.error = "Cancelled"
        except Exception as exc:
            self.status.status = "failed"
            self.status.error = str(exc)
            await manager.broadcast("error", str(exc))
        finally:
            self._process = None

    async def stop(self) -> TrainingStatus:
        if self._process and self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
        if self._task and not self._task.done():
            self._task.cancel()
        self.status.status = "failed"
        self.status.error = "Stopped by user"
        self.status.finished_at = datetime.now().isoformat()
        await manager.broadcast("status", "Training stopped")
        return self.status


runner = TrainingRunner()
