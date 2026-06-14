from __future__ import annotations

from contextlib import nullcontext
from dataclasses import asdict, dataclass
import os
from typing import Any

try:
    import torch
except Exception:
    torch = None


@dataclass(slots=True)
class TorchRuntime:
    requested_device: str
    resolved_device: str
    device_type: str
    amp_enabled: bool
    pin_memory: bool
    non_blocking: bool
    num_workers: int
    prefetch_factor: int | None
    persistent_workers: bool
    compile_enabled: bool
    tf32_enabled: bool
    batch_size: int
    torch_available: bool
    cuda_available: bool
    reason: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def label(self) -> str:
        suffix = " + AMP" if self.amp_enabled else ""
        return f"{self.resolved_device}{suffix}"


def resolve_torch_runtime(
    *,
    requested_device: str = "auto",
    use_amp: bool = False,
    pin_memory: bool = False,
    num_workers: int = 0,
    prefetch_factor: int = 2,
    persistent_workers: bool = False,
    use_torch_compile: bool = False,
    default_batch_size: int = 64,
    gpu_batch_size: int = 0,
    cpu_batch_size: int = 0,
) -> TorchRuntime:
    requested = (requested_device or "auto").strip().lower()
    if torch is None:
        return TorchRuntime(
            requested_device=requested,
            resolved_device="cpu",
            device_type="cpu",
            amp_enabled=False,
            pin_memory=False,
            non_blocking=False,
            num_workers=0,
            prefetch_factor=None,
            persistent_workers=False,
            compile_enabled=False,
            tf32_enabled=False,
            batch_size=max(1, int(cpu_batch_size or default_batch_size)),
            torch_available=False,
            cuda_available=False,
            reason="PyTorch is not installed.",
        )

    cuda_available = bool(torch.cuda.is_available())
    build_has_cuda = bool(getattr(torch.backends, "cuda", None))
    if requested == "auto":
        if cuda_available:
            resolved_device = "cuda"
            reason = "CUDA device detected automatically."
        else:
            resolved_device = "cpu"
            reason = "CUDA unavailable, using CPU fallback."
    elif requested.startswith("cuda"):
        if cuda_available:
            resolved_device = requested
            reason = "CUDA device selected explicitly."
        else:
            resolved_device = "cpu"
            if not build_has_cuda:
                reason = "CUDA requested, but this PyTorch build is CPU-only."
            else:
                reason = "CUDA requested, but no CUDA device is available."
    else:
        resolved_device = "cpu"
        reason = "CPU selected explicitly."

    device_type = "cuda" if resolved_device.startswith("cuda") else "cpu"
    tf32_enabled = False
    if device_type == "cuda":
        try:
            torch.backends.cuda.matmul.allow_tf32 = True
            torch.backends.cudnn.allow_tf32 = True
            if hasattr(torch, "set_float32_matmul_precision"):
                torch.set_float32_matmul_precision("high")
            tf32_enabled = True
        except Exception:
            tf32_enabled = False
    amp_enabled = bool(use_amp and device_type == "cuda" and hasattr(torch, "amp"))
    compile_enabled = bool(use_torch_compile and hasattr(torch, "compile"))
    effective_batch = int(default_batch_size)
    if device_type == "cuda" and gpu_batch_size:
        effective_batch = int(gpu_batch_size)
    elif device_type == "cpu" and cpu_batch_size:
        effective_batch = int(cpu_batch_size)
    effective_batch = max(1, effective_batch)

    workers = max(0, int(num_workers))
    if os.name == "nt" and workers > 0 and os.environ.get("AI_BOT_ALLOW_WINDOWS_DATALOADER_WORKERS", "").strip() != "1":
        workers = 0
        reason = f"{reason} Windows DataLoader multiprocessing disabled to avoid spawn/pickle failures."
    return TorchRuntime(
        requested_device=requested,
        resolved_device=resolved_device,
        device_type=device_type,
        amp_enabled=amp_enabled,
        pin_memory=bool(pin_memory and device_type == "cuda"),
        non_blocking=bool(device_type == "cuda"),
        num_workers=workers,
        prefetch_factor=max(2, int(prefetch_factor)) if workers > 0 else None,
        persistent_workers=bool(persistent_workers and workers > 0),
        compile_enabled=compile_enabled,
        tf32_enabled=tf32_enabled,
        batch_size=effective_batch,
        torch_available=True,
        cuda_available=cuda_available,
        reason=reason,
    )


def force_cpu_runtime(
    runtime: TorchRuntime,
    *,
    reason: str,
    cpu_batch_size: int = 0,
    default_batch_size: int = 64,
) -> TorchRuntime:
    batch_size = int(cpu_batch_size or runtime.batch_size or default_batch_size)
    batch_size = max(1, batch_size)
    return TorchRuntime(
        requested_device=runtime.requested_device,
        resolved_device="cpu",
        device_type="cpu",
        amp_enabled=False,
        pin_memory=False,
        non_blocking=False,
        num_workers=0,
        prefetch_factor=None,
        persistent_workers=False,
        compile_enabled=False,
        tf32_enabled=False,
        batch_size=batch_size,
        torch_available=runtime.torch_available,
        cuda_available=runtime.cuda_available,
        reason=reason,
    )


def build_dataloader_kwargs(runtime: TorchRuntime, *, shuffle: bool = True) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "batch_size": runtime.batch_size,
        "shuffle": shuffle,
    }
    if runtime.num_workers > 0:
        kwargs["num_workers"] = runtime.num_workers
        kwargs["persistent_workers"] = runtime.persistent_workers
        if runtime.prefetch_factor is not None:
            kwargs["prefetch_factor"] = runtime.prefetch_factor
    if runtime.pin_memory:
        kwargs["pin_memory"] = True
    return kwargs


def make_autocast_context(runtime: TorchRuntime):
    if torch is None or not runtime.amp_enabled:
        return nullcontext()
    try:
        return torch.autocast(device_type="cuda", dtype=torch.float16)
    except Exception:
        return nullcontext()


def make_grad_scaler(runtime: TorchRuntime):
    if torch is None or not runtime.amp_enabled:
        return None
    try:
        return torch.amp.GradScaler("cuda")
    except Exception:
        try:
            return torch.cuda.amp.GradScaler()
        except Exception:
            return None


def maybe_compile_model(model: Any, runtime: TorchRuntime) -> Any:
    if torch is None or not runtime.compile_enabled:
        return model
    try:
        return torch.compile(model)
    except Exception:
        return model
