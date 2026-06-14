from __future__ import annotations

import threading
from typing import Any

_TORCH_CUDA_AVAILABLE: bool | None = None
_TORCH_CUDA_CHECK_RUNNING = False


class ComputeDeviceController:
    """Compute device selection, synchronization, and CUDA availability probing."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _normalize_device_choice(self, value: object) -> str:
        device = str(value or "").strip().lower()
        return device if device in {"auto", "cpu", "cuda"} else "auto"

    def _preferred_compute_device(self) -> str:
        for candidate in (
            getattr(self.config, "sequence_device", ""),
            getattr(self.config, "next_gen_foundation_device", ""),
            getattr(self.config, "training_device", ""),
        ):
            normalized = self._normalize_device_choice(candidate)
            if normalized != "auto" or str(candidate or "").strip():
                return normalized
        return "auto"

    def _on_compute_device_var_changed(self, *_args: object) -> None:
        self._sync_device_var_pair("compute")

    def _on_training_device_var_changed(self, *_args: object) -> None:
        self._sync_device_var_pair("training")

    def _ensure_cuda_status_probe(self) -> None:
        global _TORCH_CUDA_AVAILABLE, _TORCH_CUDA_CHECK_RUNNING
        if _TORCH_CUDA_AVAILABLE is not None or _TORCH_CUDA_CHECK_RUNNING:
            return
        _TORCH_CUDA_CHECK_RUNNING = True

        def worker() -> None:
            global _TORCH_CUDA_AVAILABLE, _TORCH_CUDA_CHECK_RUNNING
            try:
                import torch as torch_runtime

                _TORCH_CUDA_AVAILABLE = bool(torch_runtime.cuda.is_available())
            except Exception:
                _TORCH_CUDA_AVAILABLE = False
            finally:
                _TORCH_CUDA_CHECK_RUNNING = False
            try:
                self.root.after(0, self._refresh_compute_device_status)
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _refresh_compute_device_status(self) -> None:
        selected = self._normalize_device_choice(self.compute_device_var.get())
        cuda_available = _TORCH_CUDA_AVAILABLE
        if cuda_available is None:
            self._ensure_cuda_status_probe()
            if selected == "cpu":
                self.compute_device_status_var.set("Resolved now: CPU")
            elif selected == "cuda":
                self.compute_device_status_var.set("Resolved now: checking CUDA...")
            else:
                self.compute_device_status_var.set("Resolved now: checking CPU/CUDA...")
            return
        if selected == "cpu":
            text = "Resolved now: CPU"
        elif selected == "cuda":
            text = "Resolved now: CUDA" if cuda_available else "Resolved now: CPU (CUDA unavailable)"
        else:
            text = "Resolved now: CUDA (auto)" if cuda_available else "Resolved now: CPU (auto)"
        self.compute_device_status_var.set(text)
