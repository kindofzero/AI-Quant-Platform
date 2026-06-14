from __future__ import annotations

import threading
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any


class TrainingRecoveryController:
    """Resume and interrupted-training recovery UI actions."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _latest_training_source_manifest_path(self, symbol: str | None = None, timeframe: str | None = None) -> str:
            raw_symbol = str(symbol or (self._selected_symbols()[0] if len(self._selected_symbols()) == 1 else "")).strip().upper()
            raw_timeframe = str(timeframe or self.timeframe_var.get() or "").strip().upper()
            manifest_dir = Path(self.config.dataset_dir) / "manifests" / "stack_training_source"
            if not manifest_dir.is_absolute():
                manifest_dir = self.app.root / manifest_dir
            if not manifest_dir.exists():
                return ""
            pattern = f"{raw_symbol}_{raw_timeframe}_*.json" if raw_symbol and raw_timeframe else "*.json"
            candidates = sorted(manifest_dir.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
            return str(candidates[0]) if candidates else ""
    def _resolved_training_resume_manifest_path(self) -> str:
            manifest_path = str(self._last_training_resume_manifest_path or self._training_snapshot_manifest_path or "").strip()
            if manifest_path and Path(manifest_path).exists():
                return manifest_path
            discovered = self._latest_training_source_manifest_path()
            if discovered:
                self._last_training_resume_manifest_path = discovered
                self._training_snapshot_manifest_path = discovered
            return discovered
    def _queue_resume_training_job(self) -> str | None:
            manifest_path = self._resolved_training_resume_manifest_path()
            if not manifest_path:
                messagebox.showwarning(
                    "Training Queue",
                    "No saved training manifest is available yet. Start training first and wait until Offline Snapshot Ready.",
                )
                return None
            path = Path(manifest_path)
            if not path.exists():
                messagebox.showerror("Training Queue", f"Saved training manifest does not exist:\n{manifest_path}")
                return None
            self._sync_layer_toggles_to_config()
            self._persist_session_settings(show_message=False)
            symbols = self._selected_symbols()
            payload = {
                "manifest_path": str(path),
                "training_mode": "train-stack",
                "symbols": symbols,
                "timeframe": self.timeframe_var.get(),
                "config": str(Path(getattr(self.app, "root", Path.cwd())) / "config.json"),
                "resume": True,
                "training_quality_preset": self._selected_training_quality_preset(),
                "training_quality_mode": "",
            }
            try:
                root_path = Path(getattr(self.app, "root", Path.cwd()))
                queued = LocalJobClient.from_root(root_path).enqueue_training_run(payload)
            except Exception as exc:
                messagebox.showerror("Training Queue", f"Cannot queue manifest training:\n{exc}")
                return None
            job_id = str(queued.get("job_id", "") or "-")
            self.status_var.set(f"Training queued: {job_id}")
            self.training_status_var.set(f"Queued manifest training: {job_id}")
            self._append_training_monitor_log(f"[queue] Manifest training queued: {job_id} | {path}")
            self._append_log(f"Training queued via LocalJobClient | job={job_id} | manifest={path}")
            self._refresh_task_monitor()
            return job_id
    def _queue_and_run_resume_training_job(self) -> None:
            job_id = self._queue_resume_training_job()
            if job_id:
                self._process_local_job_queue_until_idle(reason="resume_training")
    def _maybe_auto_recover_training_after_crash(self) -> None:
            if not bool(getattr(self.config, "auto_resume_training_after_crash", False)):
                return
            if self._is_worker_busy():
                self.root.after(15000, self._maybe_auto_recover_training_after_crash)
                return
            try:
                checkpoint = self.app.latest_interrupted_training_checkpoint()
            except Exception as exc:
                self._append_log(f"Training auto-recovery check failed: {exc}")
                return
            if not checkpoint:
                return
            checkpoint_path = str(checkpoint.get("checkpoint_path", "") or "")
            manifest_path = str(checkpoint.get("source_manifest_path", "") or checkpoint.get("training_manifest_path", "") or "")
            symbol = str(checkpoint.get("symbol", "") or "-")
            timeframe = str(checkpoint.get("timeframe", "") or self.timeframe_var.get())
            stage = str(checkpoint.get("stage", "") or "-")
            self.training_stop_event = threading.Event()

            def job() -> None:
                try:
                    summary = self.app.recover_interrupted_training(
                        checkpoint_path=checkpoint_path or None,
                        progress_callback=self.event_queue.put,
                        stop_event=self.training_stop_event,
                    )
                    self.event_queue.put(
                        {
                            "type": "train_stack_result",
                            "operation": "auto_recover_training",
                            "symbol": symbol,
                            "timeframe": timeframe,
                            "stack_family": self.config.stack_family,
                            "bars": self.config.history_bars,
                            "source_manifest_path": str(summary.get("source_manifest_path", manifest_path) or manifest_path),
                            "summary": summary,
                        }
                    )
                except InterruptedError as exc:
                    self.event_queue.put(
                        {
                            "type": "train_stack_result",
                            "operation": "auto_recover_training",
                            "symbol": symbol,
                            "timeframe": timeframe,
                            "stack_family": self.config.stack_family,
                            "bars": self.config.history_bars,
                            "source_manifest_path": manifest_path,
                            "summary": {
                                "status": "stopped",
                                "message": str(exc),
                                "source_manifest_path": manifest_path,
                                "components": [],
                            },
                        }
                    )
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Training auto-recovery failed: {exc}"})
                finally:
                    self.event_queue.put({"type": "job_done", "mode": "train_stack"})

            self._pending_process_action_key = "resume_training"
            if not self._launch_worker(job, mode="train_stack"):
                return
            self.mode_var.set("Auto Recovery")
            self.status_var.set(f"Auto-recovering interrupted training: {symbol} {timeframe}")
            self.training_status_var.set(f"Auto-recovery started from checkpoint: {stage}")
            self._open_training_monitor_window()
            self._append_training_monitor_log(f"[auto-recovery] checkpoint={checkpoint_path or '-'}")
            self._append_training_monitor_log(f"[auto-recovery] manifest={manifest_path or '-'}")
            self._append_log(f"Training auto-recovery started | symbol={symbol} | tf={timeframe} | stage={stage}")
    def _resume_training_from_last_checkpoint(self) -> None:
            if self._is_worker_busy():
                return
            manifest_path = self._resolved_training_resume_manifest_path()
            if not manifest_path:
                messagebox.showwarning(
                    "Resume training",
                    "No saved training manifest is available yet. Start training first and wait until MT5 data is downloaded.",
                )
                return
            path = Path(manifest_path)
            if not path.exists():
                messagebox.showerror("Resume training", f"Saved training manifest does not exist:\n{manifest_path}")
                return
            self._sync_layer_toggles_to_config()
            self._persist_session_settings(show_message=False)
            self._auto_prepare_selected_sequence_runtime("resume training")
            self.training_stop_event = threading.Event()
            symbol = self._selected_symbols()[0] if len(self._selected_symbols()) == 1 else "-"
            timeframe = self.timeframe_var.get()

            def job() -> None:
                try:
                    summary = self.app.train_model_stack_from_manifest(
                        manifest_path=path,
                        progress_callback=self.event_queue.put,
                        stop_event=self.training_stop_event,
                        resume=True,
                    )
                    self.event_queue.put(
                        {
                            "type": "train_stack_result",
                            "operation": "resume_training",
                            "symbol": symbol,
                            "timeframe": timeframe,
                            "stack_family": self.config.stack_family,
                            "bars": self.config.history_bars,
                            "start_date": str(summary.get("training_start_date", "") or ""),
                            "end_date": str(summary.get("training_end_date", "") or ""),
                            "source_manifest_path": str(summary.get("source_manifest_path", manifest_path) or manifest_path),
                            "summary": summary,
                        }
                    )
                except InterruptedError as exc:
                    self.event_queue.put(
                        {
                            "type": "train_stack_result",
                            "operation": "resume_training",
                            "symbol": symbol,
                            "timeframe": timeframe,
                            "stack_family": self.config.stack_family,
                            "bars": self.config.history_bars,
                            "source_manifest_path": manifest_path,
                            "summary": {
                                "status": "stopped",
                                "message": str(exc),
                                "source_manifest_path": manifest_path,
                                "components": [],
                            },
                        }
                    )
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Resume training failed: {exc}"})
                finally:
                    self.event_queue.put({"type": "job_done", "mode": "train_stack"})

            self._pending_process_action_key = "resume_training"
            if not self._launch_worker(job, mode="train_stack"):
                return
            self.mode_var.set("Resume Training")
            self.status_var.set(f"Resume training started from manifest: {path.name}")
            self.training_status_var.set(f"Resume/continue training from saved manifest: {path.name}")
            self._open_training_monitor_window()
            self._append_training_log(f"Resume training queued from manifest: {path}")
