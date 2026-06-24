from __future__ import annotations

import argparse
import csv
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


class _LazyWindowDataset:
    """Map-style dataset that builds one sequence window at a time.

    Eagerly stacking every ``(sequence_length, feature)`` window cost tens of GB
    on large frames and OOM-killed this WSL process mid-training.  Holding only
    the contiguous 2D feature matrix plus the per-window end indices keeps memory
    at O(rows); each window is sliced on demand by the DataLoader instead of being
    pre-materialized into a single ``(windows, sequence_length, feature)`` tensor.
    """

    def __init__(self, matrix: Any, labels: Any, end_indices: Any, sequence_length: int, torch_module: Any, *, with_labels: bool = True) -> None:
        import numpy as np

        self._torch = torch_module
        self._matrix = np.ascontiguousarray(matrix, dtype=np.float32)
        self._labels = labels
        self._ends = end_indices
        self._sequence_length = int(sequence_length)
        self._with_labels = bool(with_labels)

    def __len__(self) -> int:
        return int(len(self._ends))

    def __getitem__(self, index: int) -> Any:
        end = int(self._ends[index])
        start = end - self._sequence_length + 1
        window = self._torch.from_numpy(self._matrix[start : end + 1].copy())
        if self._with_labels:
            return window, self._torch.tensor(int(self._labels[end]), dtype=self._torch.long)
        return (window,)


class Mamba2Runtime:
    def __init__(
        self, d_model: int = 128, d_state: int = 64, d_conv: int = 4, expand: int = 2, headdim: int = 64
    ) -> None:
        self.d_model = int(d_model)
        self.d_state = int(d_state)
        self.d_conv = int(d_conv)
        self.expand = int(expand)
        self.headdim = int(headdim)
        self._torch: Any | None = None
        self._model: Any | None = None
        self._trading_model: Any | None = None
        self._trading_bundle: dict[str, Any] | None = None
        self._trading_artifact_path = ""
        self._device = "unknown"
        self._load_error = ""

    def load(self) -> None:
        if self._model is not None:
            return
        try:
            import torch
            from mamba_ssm import Mamba2

            device = "cuda" if torch.cuda.is_available() else "cpu"
            model = Mamba2(
                d_model=self.d_model,
                d_state=self.d_state,
                d_conv=self.d_conv,
                expand=self.expand,
                headdim=self.headdim,
            ).to(device)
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
            "service": "mamba2_wsl_bridge",
            "pid": os.getpid(),
            "model_loaded": self._model is not None,
            "trading_model_loaded": self._trading_model is not None,
            "trading_artifact_path": self._trading_artifact_path,
            "device": self._device,
            "load_error": self._load_error,
            "ready": False,
        }
        try:
            import mamba_ssm
            import torch

            payload.update(
                {
                    "torch_version": getattr(torch, "__version__", "-"),
                    "mamba_ssm": getattr(mamba_ssm, "__version__", "installed"),
                    "cuda_available": bool(torch.cuda.is_available()),
                    "cuda_device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
                    "ready": True,
                }
            )
        except Exception as exc:
            payload["load_error"] = str(exc)
        return payload

    def predict(self, series: Any) -> dict[str, Any]:
        self.load()
        torch = self._torch
        if torch is None or self._model is None:
            raise RuntimeError("Mamba-2 runtime is not loaded.")
        tensor = torch.tensor(series, dtype=torch.float32, device=self._device)
        if tensor.ndim == 1:
            tensor = tensor.unsqueeze(0).unsqueeze(-1)
        elif tensor.ndim == 2:
            tensor = tensor.unsqueeze(0)
        elif tensor.ndim != 3:
            raise ValueError("series must be a 1D, 2D or 3D numeric array")
        feature_dim = int(tensor.shape[-1])
        if feature_dim < self.d_model:
            pad = torch.zeros(*tensor.shape[:-1], self.d_model - feature_dim, dtype=tensor.dtype, device=tensor.device)
            tensor = torch.cat([tensor, pad], dim=-1)
        elif feature_dim > self.d_model:
            tensor = tensor[..., : self.d_model]
        with torch.no_grad():
            output = self._model(tensor)
            pooled = output[:, -1, :].mean(dim=-1)
            score = torch.tanh(pooled).detach().cpu().tolist()
        return {
            "ok": True,
            "mode": "untrained_runtime_smoke",
            "warning": "This bridge is installed and callable, but no trained Mamba-2 trading weights are loaded yet.",
            "input_shape": list(tensor.shape),
            "output_shape": list(output.shape),
            "device": self._device,
            "score": score,
        }

    def _imports(self) -> tuple[Any, Any]:
        import numpy as np
        import torch

        return np, torch

    def _read_csv_rows(self, path: Path) -> tuple[list[dict[str, float]], list[str]]:
        rows: list[dict[str, float]] = []
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = list(reader.fieldnames or [])
            for raw in reader:
                row: dict[str, float] = {}
                for key, value in raw.items():
                    try:
                        row[str(key)] = float(value)
                    except (TypeError, ValueError):
                        row[str(key)] = float("nan")
                rows.append(row)
        return rows, fieldnames

    def _device_name(self, torch: Any) -> str:
        return "cuda" if torch.cuda.is_available() else "cpu"

    def _build_trading_model(self, input_size: int, d_model: int) -> Any:
        from mamba_ssm import Mamba2
        from torch import nn

        d_model = max(64, int(d_model or self.d_model))
        if d_model % self.headdim != 0:
            d_model = ((d_model // self.headdim) + 1) * self.headdim

        class TradingMamba2Classifier(nn.Module):
            def __init__(
                self, feature_count: int, model_dim: int, d_state: int, d_conv: int, expand: int, headdim: int
            ) -> None:
                super().__init__()
                self.input_proj = nn.Linear(feature_count, model_dim)
                self.backbone = Mamba2(
                    d_model=model_dim,
                    d_state=d_state,
                    d_conv=d_conv,
                    expand=expand,
                    headdim=headdim,
                )
                self.norm = nn.LayerNorm(model_dim)
                self.head = nn.Linear(model_dim, 3)

            def forward(self, x: Any) -> Any:
                z = self.input_proj(x)
                z = self.backbone(z)
                z = self.norm(z[:, -1, :])
                return self.head(z)

        return TradingMamba2Classifier(
            int(input_size),
            d_model,
            self.d_state,
            self.d_conv,
            self.expand,
            self.headdim,
        )

    def _normalize_labels(self, values: Any) -> Any:
        np, _ = self._imports()
        labels = np.asarray(values, dtype=float)
        output = np.ones(labels.shape, dtype=np.int64)
        output[labels < -0.5] = 0
        output[(labels >= -0.5) & (labels <= 0.5)] = 1
        output[labels > 0.5] = 2
        return output

    def _feature_columns(self, fieldnames: list[str], requested: list[str], target_column: str) -> list[str]:
        blocked = {
            target_column,
            "time",
            "timestamp",
            "datetime",
            "date",
            "label",
            "meta_label",
            "sample_weight",
        }
        if requested:
            return [column for column in requested if column in fieldnames and column not in blocked]
        return [column for column in fieldnames if column not in blocked]

    def _make_windows(self, matrix: Any, labels: Any, sequence_length: int) -> tuple[Any, Any]:
        np, _ = self._imports()
        sequence_length = max(8, int(sequence_length or 96))
        if len(matrix) < sequence_length:
            return np.empty((0, sequence_length, matrix.shape[1]), dtype=np.float32), np.empty((0,), dtype=np.int64)
        xs = []
        ys = []
        for end in range(sequence_length - 1, len(matrix)):
            start = end - sequence_length + 1
            xs.append(matrix[start : end + 1])
            ys.append(labels[end])
        return np.asarray(xs, dtype=np.float32), np.asarray(ys, dtype=np.int64)

    def train_trading_model(self, payload: dict[str, Any]) -> dict[str, Any]:
        np, torch = self._imports()
        csv_path = Path(str(payload.get("csv_path", "") or "")).expanduser()
        raw_artifact_path = str(payload.get("artifact_path", "") or "").strip()
        artifact_path = Path(raw_artifact_path).expanduser()
        if not csv_path.exists():
            raise FileNotFoundError(f"Training CSV not found: {csv_path}")
        if not raw_artifact_path:
            raise ValueError("artifact_path is required")
        rows, fieldnames = self._read_csv_rows(csv_path)
        target_column = str(payload.get("target_column", "mamba2_target") or "mamba2_target")
        if target_column not in fieldnames:
            raise ValueError(f"Target column '{target_column}' not found in training CSV")
        feature_columns = self._feature_columns(
            fieldnames, list(payload.get("feature_columns", []) or []), target_column
        )
        if not feature_columns:
            raise ValueError("No numeric feature columns are available for Mamba-2 sidecar training")

        raw_matrix = np.asarray(
            [[row.get(column, np.nan) for column in feature_columns] for row in rows], dtype=np.float32
        )
        raw_target = np.asarray([row.get(target_column, np.nan) for row in rows], dtype=np.float32)
        finite_mask = np.isfinite(raw_target) & np.isfinite(raw_matrix).all(axis=1)
        clean_matrix = raw_matrix[finite_mask]
        clean_target = raw_target[finite_mask]
        if len(clean_matrix) < max(32, int(payload.get("sequence_length", 96) or 96)):
            raise ValueError(f"Not enough clean rows for Mamba-2 training: {len(clean_matrix)}")

        means_arr = clean_matrix.mean(axis=0).astype(np.float32)
        stds_arr = clean_matrix.std(axis=0).astype(np.float32)
        stds_arr[~np.isfinite(stds_arr) | (stds_arr == 0)] = 1.0
        matrix = np.clip((clean_matrix - means_arr) / stds_arr, -8.0, 8.0).astype(np.float32)
        labels = self._normalize_labels(clean_target)
        sequence_length = int(payload.get("sequence_length", 96) or 96)
        max_windows = int(payload.get("max_windows", 30000) or 30000)
        if max_windows > 0:
            max_rows_for_windows = int(max_windows) + max(0, int(sequence_length) - 1)
            if len(matrix) > max_rows_for_windows:
                matrix = matrix[-max_rows_for_windows:]
                labels = labels[-max_rows_for_windows:]
        sequence_length = max(8, int(sequence_length or 96))
        feature_dim = int(matrix.shape[1])
        # Window the frame by *index* only.  Each window is the slice
        # ``matrix[end - sequence_length + 1 : end + 1]`` and is materialized lazily
        # by _LazyWindowDataset, so peak memory stays O(rows x features) instead of
        # O(windows x sequence_length x features) which previously OOM-killed WSL.
        if len(matrix) >= sequence_length:
            end_indices = np.arange(sequence_length - 1, len(matrix), dtype=np.int64)
        else:
            end_indices = np.empty((0,), dtype=np.int64)
        ys = labels[end_indices] if len(end_indices) else np.empty((0,), dtype=np.int64)
        if len(end_indices) < 24 or len(set(ys.tolist())) < 2:
            raise ValueError("Mamba-2 sidecar needs at least 24 windows and 2 label classes")
        if max_windows > 0 and len(end_indices) > max_windows:
            end_indices = end_indices[-max_windows:]
            ys = labels[end_indices]
        window_count = int(len(end_indices))

        device = self._device_name(torch)
        resume_requested = bool(payload.get("resume", False))
        resumed_from_artifact = False
        previous_epochs = 0
        requested_d_model = int(payload.get("d_model", self.d_model) or self.d_model)
        model = self._build_trading_model(input_size=feature_dim, d_model=requested_d_model).to(device)
        if resume_requested and artifact_path.exists():
            try:
                previous_bundle = torch.load(artifact_path, map_location="cpu", weights_only=False)
                previous_feature_columns = list(previous_bundle.get("feature_columns", []) or [])
                if previous_feature_columns == list(feature_columns) and int(
                    previous_bundle.get("input_size", 0) or 0
                ) == feature_dim:
                    model = self._build_trading_model(
                        input_size=int(previous_bundle.get("input_size", feature_dim) or feature_dim),
                        d_model=int(previous_bundle.get("d_model", requested_d_model) or requested_d_model),
                    ).to(device)
                    model.load_state_dict(previous_bundle["state_dict"])
                    previous_epochs = int(dict(previous_bundle.get("metrics", {}) or {}).get("trained_epochs", 0) or 0)
                    resumed_from_artifact = True
            except Exception:
                resumed_from_artifact = False
        dataset = _LazyWindowDataset(matrix, labels, end_indices, sequence_length, torch, with_labels=True)
        batch_size = max(1, int(payload.get("batch_size", 64) or 64))
        if device == "cuda":
            batch_size = min(batch_size, 8)
        loader = torch.utils.data.DataLoader(
            dataset,
            batch_size=batch_size,
            shuffle=True,
            drop_last=False,
        )
        optimizer = torch.optim.AdamW(
            model.parameters(), lr=float(payload.get("learning_rate", 0.0007) or 0.0007), weight_decay=0.01
        )
        loss_fn = torch.nn.CrossEntropyLoss()
        epochs = max(1, int(payload.get("epochs", 4) or 4))
        last_loss = 0.0
        model.train()
        for _epoch in range(epochs):
            total_loss = 0.0
            total_count = 0
            for xb, yb in loader:
                xb = xb.to(device, non_blocking=True)
                yb = yb.to(device, non_blocking=True)
                optimizer.zero_grad(set_to_none=True)
                logits = model(xb)
                loss = loss_fn(logits, yb)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                total_loss += float(loss.detach().cpu()) * int(len(xb))
                total_count += int(len(xb))
            last_loss = total_loss / max(1, total_count)

        model.eval()
        predictions_chunks = []
        eval_loader = torch.utils.data.DataLoader(
            _LazyWindowDataset(matrix, labels, end_indices, sequence_length, torch, with_labels=False),
            batch_size=batch_size,
            shuffle=False,
            drop_last=False,
        )
        with torch.no_grad():
            for (xb_eval,) in eval_loader:
                logits = model(xb_eval.to(device, non_blocking=True))
                predictions_chunks.append(torch.argmax(logits, dim=1).detach().cpu().numpy())
        predictions = np.concatenate(predictions_chunks) if predictions_chunks else np.asarray([], dtype=np.int64)
        if device == "cuda":
            try:
                torch.cuda.empty_cache()
            except Exception:
                pass
        accuracy = float((predictions == ys).mean())

        bundle = {
            "state_dict": model.state_dict(),
            "feature_columns": list(feature_columns),
            "means": {column: float(means_arr[index]) for index, column in enumerate(feature_columns)},
            "stds": {column: float(stds_arr[index]) for index, column in enumerate(feature_columns)},
            "sequence_length": int(sequence_length),
            "d_model": int(getattr(model.input_proj, "out_features", self.d_model)),
            "input_size": int(feature_dim),
            "classes": ["sell", "hold", "buy"],
            "metrics": {
                "train_loss": float(last_loss),
                "train_accuracy": float(accuracy),
                "window_count": int(window_count),
                "row_count": int(len(clean_matrix)),
                "trained_epochs": int(previous_epochs + epochs),
                "resumed_from_artifact": bool(resumed_from_artifact),
                "class_balance": {str(key): int(value) for key, value in zip(*np.unique(ys, return_counts=True))},
            },
        }
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        torch.save(bundle, artifact_path)
        self._trading_model = model
        self._trading_bundle = bundle
        self._trading_artifact_path = str(artifact_path)
        self._torch = torch
        self._device = device
        return {
            "ok": True,
            "mode": "trained_trading_classifier",
            "artifact_path": str(artifact_path),
            "device": device,
            "feature_count": int(len(feature_columns)),
            "metrics": bundle["metrics"],
            "resumed_from_artifact": bool(resumed_from_artifact),
        }

    def load_trading_model(self, artifact_path: str | Path) -> dict[str, Any]:
        _, torch = self._imports()
        path = Path(str(artifact_path)).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"Mamba-2 trading artifact not found: {path}")
        bundle = torch.load(path, map_location="cpu", weights_only=False)
        model = self._build_trading_model(input_size=int(bundle["input_size"]), d_model=int(bundle["d_model"]))
        device = self._device_name(torch)
        model.load_state_dict(bundle["state_dict"])
        model.to(device)
        model.eval()
        self._trading_model = model
        self._trading_bundle = bundle
        self._trading_artifact_path = str(path)
        self._torch = torch
        self._device = device
        return {
            "ok": True,
            "mode": "loaded_trading_classifier",
            "artifact_path": str(path),
            "device": device,
            "feature_count": int(len(bundle.get("feature_columns", []))),
            "metrics": dict(bundle.get("metrics", {}) or {}),
        }

    def predict_trading_model(self, payload: dict[str, Any]) -> dict[str, Any]:
        np, torch = self._imports()
        artifact_path = str(payload.get("artifact_path", "") or "").strip()
        if artifact_path and artifact_path != self._trading_artifact_path:
            self.load_trading_model(artifact_path)
        if self._trading_model is None or self._trading_bundle is None:
            raise RuntimeError("No trained Mamba-2 trading model is loaded")
        csv_path = Path(str(payload.get("csv_path", "") or "")).expanduser()
        if not csv_path.exists():
            raise FileNotFoundError(f"Prediction CSV not found: {csv_path}")
        rows, fieldnames = self._read_csv_rows(csv_path)
        feature_columns = list(self._trading_bundle.get("feature_columns", []) or [])
        missing = [column for column in feature_columns if column not in fieldnames]
        provided_columns = set(fieldnames)
        extra = [column for column in fieldnames if column not in feature_columns]
        means = self._trading_bundle.get("means", {}) or {}
        stds = self._trading_bundle.get("stds", {}) or {}
        raw_matrix = np.asarray(
            [[row.get(column, 0.0) for column in feature_columns] for row in rows], dtype=np.float32
        )
        raw_matrix[~np.isfinite(raw_matrix)] = 0.0
        means_arr = np.asarray([float(means.get(column, 0.0)) for column in feature_columns], dtype=np.float32)
        stds_arr = np.asarray([max(float(stds.get(column, 1.0)), 1e-8) for column in feature_columns], dtype=np.float32)
        matrix = np.clip((raw_matrix - means_arr) / stds_arr, -8.0, 8.0).astype(np.float32)
        sequence_length = int(self._trading_bundle.get("sequence_length", 96) or 96)
        probabilities = np.zeros((len(matrix), 3), dtype=np.float32)
        probabilities[:, 1] = 1.0
        if len(matrix) >= sequence_length:
            batch_size = max(1, min(512, int(payload.get("batch_size", 256) or 256)))
            with torch.no_grad():
                for start_end in range(sequence_length - 1, len(matrix), batch_size):
                    stop_end = min(len(matrix), start_end + batch_size)
                    ends = list(range(start_end, stop_end))
                    xs = [matrix[end - sequence_length + 1 : end + 1] for end in ends]
                    tensor = torch.tensor(np.asarray(xs, dtype=np.float32), dtype=torch.float32, device=self._device)
                    probs = torch.softmax(self._trading_model(tensor), dim=1).detach().cpu().numpy()
                    probabilities[np.asarray(ends, dtype=int)] = probs.astype(np.float32)
        signal = np.argmax(probabilities, axis=1) - 1
        return {
            "ok": True,
            "mode": "trading_classifier_prediction",
            "artifact_path": self._trading_artifact_path,
            "device": self._device,
            "row_count": int(len(matrix)),
            "feature_alignment": {
                "expected_feature_count": int(len(feature_columns)),
                "provided_feature_count": int(len(provided_columns)),
                "missing_feature_count": int(len(missing)),
                "extra_feature_count": int(len(extra)),
                "missing_feature_preview": missing[:12],
                "extra_feature_preview": extra[:12],
                "fallback": "missing_features_filled_with_zero" if missing else "exact_or_superset",
            },
            "sell_probability": probabilities[:, 0].astype(float).tolist(),
            "hold_probability": probabilities[:, 1].astype(float).tolist(),
            "buy_probability": probabilities[:, 2].astype(float).tolist(),
            "signal": signal.astype(int).tolist(),
        }


def _json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict[str, Any]) -> None:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    try:
        handler.send_response(status)
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.send_header("Content-Length", str(len(data)))
        handler.end_headers()
        handler.wfile.write(data)
    except BrokenPipeError:
        # Client closed the connection before the response was fully written.
        # This happens when a long-running /train_trading call returns and the
        # caller-side timeout already fired.  Swallow silently so the server
        # process stays alive for subsequent requests.
        pass
    except OSError:
        pass


class BridgeHandler(BaseHTTPRequestHandler):
    runtime: Mamba2Runtime

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:
        if self.path.rstrip("/") == "/health":
            _json_response(self, 200, self.runtime.health())
            return
        _json_response(self, 404, {"ok": False, "error": "not_found"})

    def do_POST(self) -> None:
        path = self.path.rstrip("/")
        if path == "/health":
            _json_response(self, 200, self.runtime.health())
            return
        if path == "/predict":
            try:
                payload = self._read_json()
                result = self.runtime.predict(payload.get("series", []))
                _json_response(self, 200, result)
            except Exception as exc:
                _json_response(self, 500, {"ok": False, "error": str(exc)})
            return
        if path == "/train_trading":
            try:
                result = self.runtime.train_trading_model(self._read_json())
                _json_response(self, 200, result)
            except Exception as exc:
                _json_response(self, 500, {"ok": False, "error": str(exc)})
            return
        if path == "/load_trading":
            try:
                payload = self._read_json()
                result = self.runtime.load_trading_model(str(payload.get("artifact_path", "") or ""))
                _json_response(self, 200, result)
            except Exception as exc:
                _json_response(self, 500, {"ok": False, "error": str(exc)})
            return
        if path == "/predict_trading":
            try:
                result = self.runtime.predict_trading_model(self._read_json())
                _json_response(self, 200, result)
            except Exception as exc:
                _json_response(self, 500, {"ok": False, "error": str(exc)})
            return
        if path == "/shutdown":
            _json_response(self, 200, {"ok": True, "message": "shutdown_requested"})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        _json_response(self, 404, {"ok": False, "error": "not_found"})


def main() -> None:
    parser = argparse.ArgumentParser(description="Autonomous WSL Mamba-2 HTTP bridge")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--d-model", type=int, default=128)
    parser.add_argument("--d-state", type=int, default=64)
    parser.add_argument("--d-conv", type=int, default=4)
    parser.add_argument("--expand", type=int, default=2)
    parser.add_argument("--headdim", type=int, default=64)
    args = parser.parse_args()

    BridgeHandler.runtime = Mamba2Runtime(
        d_model=args.d_model,
        d_state=args.d_state,
        d_conv=args.d_conv,
        expand=args.expand,
        headdim=args.headdim,
    )
    server = ThreadingHTTPServer((args.host, args.port), BridgeHandler)
    print(
        json.dumps({"service": "mamba2_wsl_bridge", "host": args.host, "port": args.port, "pid": os.getpid()}),
        flush=True,
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
