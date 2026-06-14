from __future__ import annotations

import time
import tkinter as tk
from tkinter import messagebox
from typing import Any


class ProcessStatusController:
    """Progress, process controls, and lightweight training status helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _reset_progress(self, message: str = "idle") -> None:
        ring = getattr(self, "progress_ring", None)
        if ring is not None:
            ring.reset()
        self._hide_heavy_loader()
        self._progress_started_at = None
        self.progress_label_var.set(f"Progress: {message}")
        if hasattr(self, "training_progress_bar"):
            self.training_progress_bar.stop()
            self.training_progress_bar.configure(mode="determinate")
            self.training_progress_bar["value"] = 0
            self.training_progress_var.set(f"Training progress: {message}")

    def _progress_runtime_text(self, percent: float, *, indeterminate: bool = False) -> str:
        started_at = self.worker_started_at or self._progress_started_at
        if not started_at:
            return f"{percent:.1f}%" if not indeterminate else "running"
        elapsed = max(0.0, time.time() - started_at)
        elapsed_text = self._format_eta_seconds(elapsed)
        if indeterminate or percent <= 0.0:
            return f"running | elapsed {elapsed_text} | ETA estimating"
        if percent >= 99.9:
            return f"{percent:.1f}% | elapsed {elapsed_text} | ETA done"
        total_estimated = elapsed / (percent / 100.0)
        remaining = max(0.0, total_estimated - elapsed)
        return f"{percent:.1f}% | elapsed {elapsed_text} | ETA {self._format_eta_seconds(remaining)}"

    def _heavy_loader_modes(self) -> set[str]:
        return {
            "auto_backtest",
            "backtest",
            "dual_backtest",
            "gann_backtest",
            "mt5_backtest",
            "night_train",
            "preset_benchmarks",
            "repair_stack",
            "scanner",
            "symbols",
            "train_stack",
        }

    def _should_show_heavy_loader(self) -> bool:
        return bool(self.running_mode in self._heavy_loader_modes())

    def _update_heavy_loader(self, percent: float, message: str, runtime_text: str, *, indeterminate: bool = False) -> None:
        if not self._should_show_heavy_loader():
            self._hide_heavy_loader()
            return
        overlay = getattr(self, "heavy_loader_overlay", None)
        canvas = getattr(self, "heavy_loader_canvas", None)
        if overlay is None or canvas is None:
            return
        mode = self.running_mode or "process"
        self.heavy_loader_title_var.set(self._human_process_title(mode))
        detail = message.strip() or "Working..."
        if runtime_text:
            detail = f"{detail}\n{runtime_text}"
        self.heavy_loader_detail_var.set(detail)
        canvas.set_progress(percent, indeterminate=indeterminate or percent <= 0.0)
        overlay.place(relx=0.5, rely=0.54, anchor="center")
        overlay.lift()

    def _hide_heavy_loader(self) -> None:
        overlay = getattr(self, "heavy_loader_overlay", None)
        canvas = getattr(self, "heavy_loader_canvas", None)
        if canvas is not None:
            canvas.stop()
        if overlay is not None:
            overlay.place_forget()

    def _human_process_title(self, mode: str) -> str:
        titles = {
            "auto_backtest": "Auto Backtest Running",
            "backtest": "Python Backtest Running",
            "dual_backtest": "Python + MT5 Backtest Running",
            "gann_backtest": "Gann Backtest Running",
            "mt5_backtest": "MT5 Backtest Running",
            "night_train": "Auto Trainer Running",
            "preset_benchmarks": "Preset Benchmark Running",
            "repair_stack": "Repairing Model Stack",
            "scanner": "Scanning Symbols",
            "symbols": "Loading Symbols",
            "train_stack": "Training Model Stack",
        }
        return titles.get(mode, f"{mode} running")

    def _format_worker_elapsed(self) -> str:
        if not self.worker_started_at:
            return "00:00:00"
        elapsed_seconds = max(0, int(time.time() - self.worker_started_at))
        return f"{elapsed_seconds // 3600:02d}:{(elapsed_seconds % 3600) // 60:02d}:{elapsed_seconds % 60:02d}"

    def _run_last_process_again(self) -> None:
        if self._is_worker_busy():
            return
        action_key = self.last_process_action_key or self.last_process_mode
        action_map = {
            "backtest": self._run_backtest,
            "mt5_backtest": self._run_mt5_backtest,
            "gann_backtest": self._run_gann_backtest,
            "scanner": self._run_trend_scan,
            "train_stack": self._train_model_stack,
            "resume_training": self._resume_training_from_last_checkpoint,
            "repair_stack": self._repair_failed_components,
            "night_train": self._start_night_training_queue,
            "live": self._start_live,
            "symbols": self._load_symbols,
            "mt5_connection": lambda: self._run_mt5_connection(refresh_only=False, silent=False),
            "preset_benchmarks": self._run_preset_benchmarks,
        }
        callback = action_map.get(str(action_key or ""))
        if callback is None:
            messagebox.showinfo("Run again", "No previous process is available to run again yet.")
            return
        self.status_var.set(f"Restarting last process: {action_key}")
        callback()

    def _stop_active_process(self) -> None:
        if self.worker_thread is None or not self.worker_thread.is_alive():
            self._set_process_state("idle", "No active process", "Program is ready for the next task.")
            return
        mode = self.running_mode or "unknown"
        if mode == "live":
            self._stop_live()
            self._set_process_state("stopping", "Stopping live trading", "Live engine received a stop request.")
            return
        if mode in {"train_stack", "repair_stack", "night_train"}:
            self._stop_training_forcefully()
            self._set_process_state(
                "stopping",
                f"Stopping {mode}",
                "Training received a stop request and will stop at the next safe checkpoint.",
            )
            return
        self.stop_event.set()
        self.training_stop_event.set()
        self._set_process_state(
            "stopping",
            f"Stop requested for {mode}",
            "This process may finish the current safe operation before it releases the UI.",
        )
        self.status_var.set(f"Stop requested for {mode}")
        self._append_log(f"Stop requested for {mode} from process control bar")

    def _active_training_component_labels(self) -> list[str]:
        labels = ["CatBoost meta", "Tree ensemble"]
        if self.layer_toggle_vars["enable_xlstm_layer"].get():
            labels.append("xLSTM")
        if self.layer_toggle_vars["enable_tcn_layer"].get():
            labels.append("TCN")
        if self.layer_toggle_vars["enable_patchtst_layer"].get():
            labels.append("PatchTST")
        if self.layer_toggle_vars["enable_tft_layer"].get():
            labels.append("TFT")
        if self.layer_toggle_vars["enable_timesnet_layer"].get():
            labels.append("TimesNet")
        if self.layer_toggle_vars["enable_orderflow_tick_ai_layer"].get():
            labels.append("Order Flow CNN-Transformer")
        if self.layer_toggle_vars["enable_ai_scalper_layer"].get():
            labels.append("AI Scalper constraints")
        if bool(getattr(self.config, "adaptive_scalper_enabled", False)):
            labels.append("Adaptive Scalper AI")
        if self.layer_toggle_vars["enable_portfolio_optimization_layer"].get():
            labels.append("Portfolio optimizer")
        if self.layer_toggle_vars["enable_gru_layer"].get():
            labels.append("GRU")
        if self.layer_toggle_vars["enable_mamba_layer"].get():
            labels.append("Mamba")
        if self.layer_toggle_vars["enable_xgboost_stacker"].get():
            labels.append("XGBoost director")
        return labels

    def _refresh_training_summary(self) -> None:
        components = self._active_training_component_labels()
        symbols = self._selected_symbols()
        symbol_text = symbols[0] if len(symbols) == 1 else ("multiple selected" if symbols else "none selected")
        deep_tfs = [item.strip().upper() for item in self.training_timeframes_var.get().split(",") if item.strip()]
        tf_preview = ", ".join(deep_tfs[:5]) if deep_tfs else "-"
        if len(deep_tfs) > 5:
            tf_preview = f"{tf_preview}, +{len(deep_tfs) - 5}"
        training_start = self.training_start_date_var.get().strip() or "-"
        training_end = self.training_end_date_var.get().strip() or "-"
        self.training_summary_var.set(
            f"Dedicated target: {symbol_text} @ {self.timeframe_var.get().strip() or self.config.timeframe}\n"
            f"Stack family: {self.stack_family_var.get().strip() or self.config.stack_family}\n"
            f"Training period: {training_start} .. {training_end}\n"
            f"Quality preset: {self._selected_training_quality_preset()}\n"
            f"Advanced router: {self.next_gen_router_var.get().strip() or self.config.next_gen_router_mode} | "
            f"Strict risk: {'ON' if self.next_gen_strict_risk_var.get() else 'OFF'}\n"
            f"Foundation mode: {self.next_gen_foundation_mode_var.get().strip() or self.config.normalized_next_gen_foundation_mode()} | "
            f"Sources: {', '.join(self.config.next_gen_foundation_sources) if self.config.next_gen_foundation_sources else 'disabled'} | "
            f"Windows: {self.foundation_max_windows_var.get().strip() or self.config.next_gen_foundation_max_windows}\n"
            f"Models in stack: {len(components)} -> {', '.join(components)}\n"
            f"Epochs: {self.training_epochs_var.get().strip() or '-'} | Batch: {self.training_batch_var.get().strip() or '-'} | "
            f"GPU batch: {self.training_gpu_batch_var.get().strip() or '-'} | Device: {self.training_device_var.get().strip() or 'auto'} | "
            f"AMP: {'ON' if self.training_amp_var.get() else 'OFF'}\n"
            f"Sequence length: {self.training_sequence_length_var.get().strip() or '-'} | Hidden: {self.training_hidden_size_var.get().strip() or '-'} | "
            f"Min samples: {self.training_min_samples_var.get().strip() or '-'}\n"
            f"Deep timeframe set: {tf_preview}\n"
            f"RL Risk: {self.rl_risk_runtime_var.get().strip()}/{self.rl_risk_algorithm_var.get().strip().upper()} | "
            f"FinRL: {self.finrl_runtime_var.get().strip()}/{self.finrl_algorithm_var.get().strip().upper()}\n"
            f"Regime Detection: {self.regime_detection_method_var.get().strip()} | states={self.regime_detection_states_var.get().strip() or '-'}"
        )

    def _manual_refresh_training_workspace(self) -> None:
        self.status_var.set("Training: manual refresh started...")
        try:
            self._load_latest_preset_benchmark_summary()
            self._refresh_symbol_model_status()
            self._refresh_training_summary()
            if self.trained_models_tree is not None:
                self._refresh_trained_models_catalog(refresh_top=False, force=True)
            if self.top_models_tree is not None:
                self._refresh_top_models_panel()
            self.training_status_var.set("Training workspace refreshed manually.")
            self.status_var.set("Training оновлено вручну.")
        except Exception as exc:
            self.training_status_var.set(f"Training refresh failed: {exc}")
            self.status_var.set("Training refresh failed.")
            self._append_log(f"Manual Training refresh failed: {exc}")

    def _schedule_light_status_refresh(self, *, delay_ms: int | None = None) -> None:
        delay_ms = self._coalesced_background_delay_ms(delay_ms, "_background_refresh_interval_ms")
        existing_job = getattr(self, "_light_status_refresh_job", None)
        if existing_job:
            try:
                self.root.after_cancel(existing_job)
            except tk.TclError:
                pass
        self._light_status_refresh_job = self.root.after(delay_ms, self._run_light_status_refresh)

    def _run_light_status_refresh(self) -> None:
        self._light_status_refresh_job = None
        try:
            self._refresh_preset_summary()
            self._refresh_symbol_model_status()
            self._refresh_training_summary()
        except Exception as exc:
            self._append_log(f"Light status refresh failed: {exc}")
