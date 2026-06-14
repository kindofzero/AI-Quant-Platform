from __future__ import annotations

import argparse
import json
import os
from http.server import ThreadingHTTPServer
from typing import Any

from serving.mamba2_wsl.server import BridgeHandler, Mamba2Runtime


class Mamba3Runtime(Mamba2Runtime):
    def _import_mamba3(self) -> Any:
        errors: list[str] = []
        for module_name, attr_name in (
            ("mamba_ssm", "Mamba3"),
            ("mamba_ssm.modules.mamba3", "Mamba3"),
            ("mamba_ssm.modules.mamba3_simple", "Mamba3"),
        ):
            try:
                module = __import__(module_name, fromlist=[attr_name])
                model_cls = getattr(module, attr_name)
                return model_cls
            except Exception as exc:
                errors.append(f"{module_name}.{attr_name}: {exc}")
        raise ImportError(
            "Mamba-3 class was not found in mamba_ssm. Install a Mamba-3 capable mamba-ssm build in the Linux venv. "
            + " | ".join(errors)
        )

    def _build_mamba3_layer(self, model_dim: int) -> Any:
        Mamba3 = self._import_mamba3()
        attempts = (
            {
                "d_model": int(model_dim),
                "d_state": self.d_state,
                "d_conv": self.d_conv,
                "expand": self.expand,
                "headdim": self.headdim,
            },
            {
                "d_model": int(model_dim),
                "d_state": self.d_state,
                "d_conv": self.d_conv,
                "expand": self.expand,
            },
            {"d_model": int(model_dim)},
        )
        errors: list[str] = []
        for kwargs in attempts:
            try:
                return Mamba3(**kwargs)
            except TypeError as exc:
                errors.append(str(exc))
        raise TypeError("Could not construct Mamba3 with supported constructor variants: " + " | ".join(errors))

    def load(self) -> None:
        if self._model is not None:
            return
        try:
            import torch

            device = "cuda" if torch.cuda.is_available() else "cpu"
            model = self._build_mamba3_layer(self.d_model).to(device)
            model.eval()
            self._torch = torch
            self._model = model
            self._device = device
            self._load_error = ""
        except Exception as exc:
            self._load_error = str(exc)
            raise

    def health(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "service": "mamba3_linux_bridge",
            "pid": os.getpid(),
            "model_loaded": self._model is not None,
            "trading_model_loaded": self._trading_model is not None,
            "trading_artifact_path": self._trading_artifact_path,
            "device": self._device,
            "load_error": self._load_error,
            "mamba3_available": False,
            "ready": False,
        }
        try:
            import torch
            import mamba_ssm

            self._import_mamba3()
            payload.update(
                {
                    "torch_version": getattr(torch, "__version__", "-"),
                    "mamba_ssm": getattr(mamba_ssm, "__version__", "installed"),
                    "mamba3_available": True,
                    "cuda_available": bool(torch.cuda.is_available()),
                    "cuda_device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
                    "ready": True,
                }
            )
        except Exception as exc:
            payload["load_error"] = str(exc)
        return payload

    def _build_trading_model(self, input_size: int, d_model: int) -> Any:
        import torch
        from torch import nn

        d_model = max(64, int(d_model or self.d_model))
        if d_model % self.headdim != 0:
            d_model = ((d_model // self.headdim) + 1) * self.headdim

        outer = self

        class TradingMamba3Classifier(nn.Module):
            def __init__(self, feature_count: int, model_dim: int) -> None:
                super().__init__()
                self.input_proj = nn.Linear(feature_count, model_dim)
                self.backbone = outer._build_mamba3_layer(model_dim)
                self.norm = nn.LayerNorm(model_dim)
                self.head = nn.Linear(model_dim, 3)

            def forward(self, x: Any) -> Any:
                z = self.input_proj(x)
                z = self.backbone(z)
                z = self.norm(z[:, -1, :])
                return self.head(z)

        return TradingMamba3Classifier(int(input_size), d_model)


def main() -> None:
    parser = argparse.ArgumentParser(description="Autonomous Linux Mamba-3 HTTP bridge")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--d-model", type=int, default=96)
    parser.add_argument("--d-state", type=int, default=64)
    parser.add_argument("--d-conv", type=int, default=4)
    parser.add_argument("--expand", type=int, default=2)
    parser.add_argument("--headdim", type=int, default=64)
    args = parser.parse_args()

    BridgeHandler.runtime = Mamba3Runtime(
        d_model=args.d_model,
        d_state=args.d_state,
        d_conv=args.d_conv,
        expand=args.expand,
        headdim=args.headdim,
    )
    server = ThreadingHTTPServer((args.host, args.port), BridgeHandler)
    print(json.dumps({"service": "mamba3_linux_bridge", "host": args.host, "port": args.port, "pid": os.getpid()}), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
