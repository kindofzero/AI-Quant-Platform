from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

from config import save_config
from serving.mamba2_wsl.client import Mamba2BridgeClient, wsl_executable
from stack_aliases import canonical_stack_family


class SequenceRuntimeController:
    """Stack variant, sequence runtime, and Mamba bridge UI helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _canonical_stack_variant_key(self, variant: object) -> str:
        value = str(variant or "").strip().lower()
        if value in {"mamba2_scaffold", "next_gen_sequence_ensemble", "ngse"}:
            return "ngse"
        if value == "mamba2":
            return "mamba_style"
        return value

    def _display_stack_variant_name(self, variant: object) -> str:
        key = self._canonical_stack_variant_key(variant)
        if key == "ngse":
            return "NGSE"
        if key == "mamba_style":
            return "mamba_style"
        return str(variant or "").strip() or "-"

    def _refresh_stack_badges(self) -> None:
        family = canonical_stack_family(self.stack_family_var.get().strip().lower() or self.config.stack_family)
        runtime = self.experimental_foundation_runtime_var.get().strip().lower() or "disabled"
        strict_risk_on = bool(self.next_gen_strict_risk_var.get())

        family_label = {
            "current": "Family: Current",
            "next_gen": "Family: Next Gen",
            "mamba_style": "Family: Mamba Style",
            "xlstm_chronos_lab": "Family: xLSTM + Chronos",
            "mamba2_ssd_lab": "Family: Mamba-2 SSD",
        }.get(family, f"Family: {family or '-'}")
        self.stack_family_badge_var.set(family_label)

        if runtime == "mamba2_ssd_wsl":
            bridge_state = "ON" if bool(self.wsl_mamba2_bridge_enabled_var.get()) else "OFF"
            runtime_label = f"Runtime: Mamba-2 WSL ({bridge_state})"
        else:
            runtime_label = "Runtime: Disabled" if runtime == "disabled" else f"Runtime: {runtime}"
        self.stack_runtime_badge_var.set(runtime_label)
        self.stack_risk_badge_var.set(f"Risk: {'Strict ON' if strict_risk_on else 'Strict OFF'}")

        if self.stack_family_badge_label is not None:
            family_style = {
                "current": "StackBadgeSlate.TLabel",
                "next_gen": "StackBadgeBlue.TLabel",
                "mamba_style": "StackBadgeAmber.TLabel",
                "xlstm_chronos_lab": "StackBadgeTeal.TLabel",
                "mamba2_ssd_lab": "StackBadgeBlue.TLabel",
            }.get(family, "StackBadgeNeutral.TLabel")
            self.stack_family_badge_label.configure(style=family_style)
        if self.stack_runtime_badge_label is not None:
            runtime_style = "StackBadgeNeutral.TLabel" if runtime == "disabled" else "StackBadgeBlue.TLabel"
            self.stack_runtime_badge_label.configure(style=runtime_style)
        if self.stack_risk_badge_label is not None:
            self.stack_risk_badge_label.configure(
                style="StackBadgeTeal.TLabel" if strict_risk_on else "StackBadgeAmber.TLabel"
            )

    def _refresh_mamba2_blend_applied_label(self) -> None:
        applied = max(0.0, min(float(getattr(self.config, "wsl_mamba2_blend_weight", 0.0) or 0.0), 1.0))
        self.wsl_mamba2_blend_applied_var.set(f"Applied: {applied:.2f}")

    def _refresh_mamba3_blend_applied_label(self) -> None:
        applied = max(0.0, min(float(getattr(self.config, "mamba3_blend_weight", 0.30) or 0.30), 1.0))
        self.mamba3_blend_applied_var.set(f"Applied: {applied:.2f}")

    def _is_mamba2_ssd_runtime_context(self) -> bool:
        family = canonical_stack_family(self.stack_family_var.get().strip().lower() or getattr(self.config, "stack_family", "current"))
        scenario = (self.stack_scenario_var.get().strip().lower() or str(getattr(self.config, "selected_stack_scenario", "") or "").strip().lower())
        runtime = (
            self.experimental_foundation_runtime_var.get().strip().lower()
            or str(getattr(self.config, "experimental_foundation_runtime", "") or "").strip().lower()
        )
        preset = (self.layer_preset_var.get().strip().lower() or str(getattr(self.config, "selected_layer_preset", "") or "").strip().lower())
        return (
            family == "mamba2_ssd_lab"
            or runtime == "mamba2_ssd_wsl"
            or "mamba2_ssd" in scenario
            or "mamba2_ssd" in preset
            or "mamba-2 ssd" in scenario
        )

    def _is_mamba3_runtime_context(self) -> bool:
        family = canonical_stack_family(self.stack_family_var.get().strip().lower() or getattr(self.config, "stack_family", "current"))
        scenario = (self.stack_scenario_var.get().strip().lower() or str(getattr(self.config, "selected_stack_scenario", "") or "").strip().lower())
        runtime = (
            self.experimental_foundation_runtime_var.get().strip().lower()
            or str(getattr(self.config, "experimental_foundation_runtime", "") or "").strip().lower()
        )
        preset = (self.layer_preset_var.get().strip().lower() or str(getattr(self.config, "selected_layer_preset", "") or "").strip().lower())
        return (
            family == "mamba3_lab"
            or runtime == "mamba3_ssm_linux"
            or "mamba3" in scenario
            or "mamba3" in preset
            or "mamba-3" in scenario
            or "mamba-3" in preset
        )

    def _auto_prepare_mamba3_runtime(self, reason: str, *, persist: bool = True) -> None:
        if not self._enable_mamba3_runtime_settings():
            return
        if persist:
            try:
                save_config(self.config, self.config_path)
            except OSError as exc:
                self._append_log(f"Could not persist Mamba-3 auto settings: {exc}")
        self._append_log(f"Mamba-3 Linux runtime selected ({reason}) | blend={float(getattr(self.config, 'mamba3_blend_weight', 0.30) or 0.30):.2f}")

    def _auto_prepare_mamba2_ssd_runtime(self, reason: str, *, persist: bool = True) -> None:
        if not self._enable_mamba2_ssd_runtime_settings():
            return
        if persist:
            try:
                save_config(self.config, self.config_path)
            except OSError as exc:
                self._append_log(f"Could not persist Mamba-2 SSD auto settings: {exc}")
        if self._mamba2_auto_prepare_running:
            return
        self._mamba2_auto_prepare_running = True
        self._set_mamba2_bridge_status(f"Mamba-2 auto prepare ({reason}): starting WSL bridge...")

        def worker() -> None:
            try:
                client = self._mamba2_bridge_client()
                start_result = client.start(wait_seconds=75)
                if not bool(start_result.get("ok", False)):
                    result = {"ok": False, "error": start_result.get("error", "Bridge did not start."), "step": "start"}
                else:
                    result = {"ok": True, "health": client.health(), "step": "health"}
                self.root.after(0, lambda result=result: self._finish_mamba2_auto_prepare(reason, result))
            except Exception as exc:
                self.root.after(0, lambda exc=exc: self._finish_mamba2_auto_prepare(reason, {"ok": False, "error": str(exc)}))

        threading.Thread(target=worker, daemon=True).start()

    def _auto_prepare_selected_sequence_runtime(self, reason: str, *, persist: bool = True) -> None:
        if self._is_mamba3_runtime_context():
            self._auto_prepare_mamba3_runtime(reason, persist=persist)
            return
        if self._is_mamba2_ssd_runtime_context():
            self._auto_prepare_mamba2_ssd_runtime(reason, persist=persist)

    def _finish_mamba2_auto_prepare(self, reason: str, result: dict[str, object]) -> None:
        self._mamba2_auto_prepare_running = False
        self._handle_mamba2_bridge_result(f"Mamba-2 auto prepare ({reason})", result)

    def _parse_mamba2_blend_weight_entry(self) -> float:
        raw_value = self.wsl_mamba2_blend_weight_var.get().strip().replace(",", ".")
        try:
            blend = float(raw_value)
        except (TypeError, ValueError) as exc:
            raise ValueError("Blend має бути числом від 0.00 до 1.00.") from exc
        if not 0.0 <= blend <= 1.0:
            raise ValueError("Blend має бути в діапазоні 0.00..1.00.")
        return blend

    def _parse_mamba3_blend_weight_entry(self) -> float:
        raw_value = self.mamba3_blend_weight_var.get().strip().replace(",", ".")
        try:
            blend = float(raw_value)
        except (TypeError, ValueError) as exc:
            raise ValueError("Mamba-3 Blend має бути числом від 0.00 до 1.00.") from exc
        if not 0.0 <= blend <= 1.0:
            raise ValueError("Mamba-3 Blend має бути в діапазоні 0.00..1.00.")
        return blend

    def _apply_mamba2_blend_weight(self) -> None:
        try:
            blend = self._parse_mamba2_blend_weight_entry()
        except ValueError as exc:
            messagebox.showwarning("Mamba-2 Blend", str(exc))
            self.wsl_mamba2_blend_weight_var.set(f"{float(getattr(self.config, 'wsl_mamba2_blend_weight', 0.0) or 0.0):.2f}")
            return
        self._sync_layer_toggles_to_config()
        self._sync_session_settings_to_config()
        self.wsl_mamba2_blend_weight_var.set(f"{blend:.2f}")
        self.config.wsl_mamba2_blend_weight = blend
        self.app.config.wsl_mamba2_blend_weight = blend
        self._refresh_mamba2_blend_applied_label()
        try:
            save_config(self.config, self.config_path)
        except OSError as exc:
            self._append_log(f"Could not save Mamba-2 Blend: {exc}")
            messagebox.showerror("Mamba-2 Blend", f"Blend застосовано в поточній сесії, але config.json не збережено:\n{exc}")
            return
        self._refresh_preset_summary()
        self._refresh_backtest_help()
        self._refresh_symbol_model_status()
        self._append_log(f"Applied Mamba-2 WSL Blend: {blend:.2f}")
        self.status_var.set(f"Mamba-2 Blend applied: {blend:.2f}")
        messagebox.showinfo("Mamba-2 Blend", f"Blend застосовано: {blend:.2f}")

    def _apply_mamba3_blend_weight(self) -> None:
        try:
            blend = self._parse_mamba3_blend_weight_entry()
        except ValueError as exc:
            messagebox.showwarning("Mamba-3 Blend", str(exc))
            self.mamba3_blend_weight_var.set(f"{float(getattr(self.config, 'mamba3_blend_weight', 0.30) or 0.30):.2f}")
            return
        self._sync_layer_toggles_to_config()
        self._sync_session_settings_to_config()
        self.mamba3_blend_weight_var.set(f"{blend:.2f}")
        self.config.mamba3_blend_weight = blend
        self.app.config.mamba3_blend_weight = blend
        self.config.backtest_mamba3_blend_weight = blend
        self.app.config.backtest_mamba3_blend_weight = blend
        if self._is_mamba3_runtime_context():
            self._enable_mamba3_runtime_settings()
        self._refresh_mamba3_blend_applied_label()
        try:
            save_config(self.config, self.config_path)
        except OSError as exc:
            self._append_log(f"Could not save Mamba-3 Blend: {exc}")
            messagebox.showerror("Mamba-3 Blend", f"Blend застосовано в поточній сесії, але config.json не збережено:\n{exc}")
            return
        self._refresh_preset_summary()
        self._refresh_backtest_help()
        self._refresh_symbol_model_status()
        self._append_log(f"Applied Mamba-3 Linux Blend: {blend:.2f}")
        self.status_var.set(f"Mamba-3 Blend applied: {blend:.2f}")
        messagebox.showinfo("Mamba-3 Blend", f"Blend застосовано: {blend:.2f}")

    def _browse_external_model_env_root(self) -> None:
        current_value = self.external_model_env_root_var.get().strip()
        initial_dir = current_value or str(Path(getattr(self.config, "external_model_env_root", "") or ".").expanduser())
        selected_dir = filedialog.askdirectory(
            parent=self.root,
            title="Вибери папку з зовнішніми model envs",
            initialdir=initial_dir,
            mustexist=True,
        )
        if not selected_dir:
            return
        self.external_model_env_root_var.set(selected_dir)
        if self._persist_session_settings(show_message=False):
            self._refresh_preset_summary()
            self._refresh_backtest_help()
            self.status_var.set(f"External runtime env root updated: {selected_dir}")
            self._append_log(f"Updated external model env root: {selected_dir}")

    def _mamba2_bridge_client(self, *, sync_session: bool = True) -> Mamba2BridgeClient:
        if sync_session:
            self._sync_session_settings_to_config()
        return Mamba2BridgeClient(
            host=str(getattr(self.config, "wsl_mamba2_bridge_host", "127.0.0.1") or "127.0.0.1"),
            port=int(getattr(self.config, "wsl_mamba2_bridge_port", 8765) or 8765),
            distro=str(getattr(self.config, "wsl_mamba2_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04"),
            venv_path=str(getattr(self.config, "wsl_mamba2_bridge_venv_path", "~/.venvs/mamba2_bot") or "~/.venvs/mamba2_bot"),
            workspace=Path(getattr(self.app, "root", Path(__file__).resolve().parent)),
            timeout_seconds=float(getattr(self.config, "wsl_mamba2_bridge_timeout_seconds", 3.0) or 3.0),
        )

    def _safe_bridge_cleanup_log(self, message: str) -> None:
        try:
            self._append_log(message)
        except Exception:
            pass

    def _shutdown_mamba2_bridge_on_exit(self) -> None:
        if bool(getattr(self, "_mamba2_bridge_exit_cleanup_done", False)):
            return
        self._mamba2_bridge_exit_cleanup_done = True
        client: Mamba2BridgeClient | None = None
        was_running = False
        try:
            client = self._mamba2_bridge_client(sync_session=False)
            client.timeout_seconds = max(float(client.timeout_seconds), 5.0)
            was_running = client.is_running()
            if was_running:
                client.stop()
                time.sleep(0.75)
                if not client.is_running():
                    self._safe_bridge_cleanup_log("Mamba-2 WSL bridge stopped on application exit.")
                    return
        except Exception as exc:
            if was_running:
                self._safe_bridge_cleanup_log(f"Mamba-2 WSL bridge graceful shutdown failed: {exc}")
        if was_running:
            self._kill_mamba2_bridge_processes_on_exit(client)

    def _kill_mamba2_bridge_processes_on_exit(self, client: Mamba2BridgeClient | None = None) -> None:
        try:
            distro = str(
                (client.distro if client is not None else None)
                or getattr(self.config, "wsl_mamba2_bridge_distro", "Ubuntu-24.04")
                or "Ubuntu-24.04"
            )
            port = int(
                (client.port if client is not None else 0)
                or getattr(self.config, "wsl_mamba2_bridge_port", 8765)
                or 8765
            )
            command = f"pkill -f 'serving\\.mamba2_wsl\\.server.*--port {port}' || true"
            subprocess.run(
                [wsl_executable(), "-d", distro, "bash", "-lc", command],
                cwd=str(Path(getattr(self.app, "root", Path.cwd()))),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                timeout=8,
                check=False,
            )
            self._safe_bridge_cleanup_log(f"Mamba-2 WSL bridge process cleanup completed for port {port}.")
        except Exception as exc:
            self._safe_bridge_cleanup_log(f"Mamba-2 WSL bridge process cleanup skipped: {exc}")

    def _ensure_mamba2_bridge_exit_watchdog(self) -> None:
        if bool(getattr(self, "_mamba2_bridge_watchdog_started", False)):
            return
        try:
            client = self._mamba2_bridge_client(sync_session=False)
            distro = client.distro.replace("'", "''")
            port = int(client.port)
            owner_pid = int(os.getpid())
            wsl_path = wsl_executable().replace("'", "''")
            ps_script = (
                "$ErrorActionPreference='SilentlyContinue'; "
                f"$owner={owner_pid}; $distro='{distro}'; $port={port}; $wsl='{wsl_path}'; "
                "while (Get-Process -Id $owner -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 5 }; "
                "& $wsl -d $distro bash -lc \"pkill -f 'serving\\.mamba2_wsl\\.server.*--port $port' || true\" | Out-Null"
            )
            subprocess.Popen(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-WindowStyle",
                    "Hidden",
                    "-Command",
                    ps_script,
                ],
                cwd=str(Path(getattr(self.app, "root", Path.cwd()))),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            self._mamba2_bridge_watchdog_started = True
            self._safe_bridge_cleanup_log(f"Mamba-2 WSL bridge exit watchdog armed for GUI PID {owner_pid}.")
        except Exception as exc:
            self._safe_bridge_cleanup_log(f"Mamba-2 WSL bridge exit watchdog skipped: {exc}")

    def _set_mamba2_bridge_status(self, message: str) -> None:
        self.wsl_mamba2_bridge_status_var.set(message)
        lower_message = str(message or "").lower()
        if "ready" in lower_message:
            detail = ""
            marker = "device="
            if marker in lower_message:
                detail = str(message).split(marker, 1)[1].split("|", 1)[0].strip()
            self._set_mamba2_bridge_health_text("READY", detail)
        elif "running" in lower_message or "starting" in lower_message:
            self._set_mamba2_bridge_health_text("STARTING")
        elif "failed" in lower_message or "error" in lower_message:
            self._set_mamba2_bridge_health_text("ERROR")
        elif "off" in lower_message or "stopped" in lower_message:
            self._set_mamba2_bridge_health_text("OFF")
        self.status_var.set(message)
        self._append_log(message)

    def _run_mamba2_bridge_task(self, title: str, task: object) -> None:
        self._set_mamba2_bridge_status(f"{title}: running...")

        def worker() -> None:
            try:
                result = task()
                self.root.after(0, lambda result=result: self._handle_mamba2_bridge_result(title, result))
            except Exception as exc:
                self.root.after(0, lambda exc=exc: self._set_mamba2_bridge_status(f"{title}: failed | {exc}"))

        threading.Thread(target=worker, daemon=True).start()

    def _handle_mamba2_bridge_result(self, title: str, result: dict[str, object]) -> None:
        if "health" in result and isinstance(result.get("health"), dict):
            health = dict(result.get("health", {}) or {})
        else:
            health = result
        if health.get("ok") is False:
            self._set_mamba2_bridge_status(f"{title}: failed | {health.get('error', '-')}")
            return
        torch_version = health.get("torch_version", "-")
        cuda_device = health.get("cuda_device", health.get("device", "-"))
        ready = bool(health.get("ready", result.get("ok", False)))
        suffix = "READY" if ready else "PARTIAL"
        smoke = result.get("smoke") if isinstance(result.get("smoke"), dict) else {}
        smoke_text = " | smoke=OK" if bool(smoke.get("ok", False)) else ""
        if ready:
            self._ensure_mamba2_bridge_exit_watchdog()
            detail = str(cuda_device or torch_version or "").strip()
            self._set_mamba2_bridge_health_text("READY", detail)
        else:
            self._set_mamba2_bridge_health_text("STALE", "partial")
        self._set_mamba2_bridge_status(f"Mamba-2 WSL bridge: {suffix} | torch={torch_version} | device={cuda_device}{smoke_text}")

    def _probe_mamba2_bridge(self) -> None:
        self._run_mamba2_bridge_task("Mamba-2 bridge check", lambda: self._mamba2_bridge_client().health())

    def _start_mamba2_bridge(self) -> None:
        self._persist_session_settings(show_message=False)
        self._run_mamba2_bridge_task("Mamba-2 bridge start", lambda: self._mamba2_bridge_client().start())

    def _one_click_launch_mamba2_bridge(self) -> None:
        self.wsl_mamba2_bridge_enabled_var.set(True)
        self._persist_session_settings(show_message=False)

        def task() -> dict[str, object]:
            client = self._mamba2_bridge_client()
            start_result = client.start(wait_seconds=75)
            if not bool(start_result.get("ok", False)):
                return {
                    "ok": False,
                    "error": start_result.get("error", "Bridge did not start."),
                    "step": "start",
                }
            health = client.health()
            sample = [[0.0, 0.01, -0.02, 0.03] for _ in range(64)]
            smoke_client = self._mamba2_bridge_client()
            smoke_client.timeout_seconds = max(float(smoke_client.timeout_seconds), 120.0)
            smoke = smoke_client.predict(sample)
            if not bool(smoke.get("ok", False)):
                return {
                    "ok": False,
                    "error": smoke.get("error", "Smoke predict failed."),
                    "step": "smoke_predict",
                    "health": health,
                }
            return {
                "ok": True,
                "health": health,
                "smoke": smoke,
                "step": "ready",
            }

        self._run_mamba2_bridge_task("Mamba-2 one-click launch", task)

    def _stop_mamba2_bridge(self) -> None:
        self._run_mamba2_bridge_task("Mamba-2 bridge stop", lambda: self._mamba2_bridge_client().stop())

    def _smoke_predict_mamba2_bridge(self) -> None:
        sample = [[0.0, 0.01, -0.02, 0.03] for _ in range(64)]
        def task() -> dict[str, object]:
            client = self._mamba2_bridge_client()
            client.timeout_seconds = max(float(client.timeout_seconds), 90.0)
            return client.predict(sample)

        self._run_mamba2_bridge_task("Mamba-2 smoke predict", task)

    def _startup_launch_command(self) -> str:
        if getattr(sys, "frozen", False):
            executable = Path(sys.executable).resolve()
            return f'start "" "{executable}"'
        executable = Path(sys.executable).resolve()
        script_path = Path(__file__).resolve().with_name("main.py")
        return f'start "" "{executable}" "{script_path}" --mode ui'
