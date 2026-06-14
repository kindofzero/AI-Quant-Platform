from __future__ import annotations

from pathlib import Path


class OnnxRuntimeUnavailableError(RuntimeError):
    pass


class OnnxSessionManager:
    def __init__(self) -> None:
        self._sessions: dict[str, object] = {}
        try:
            import onnxruntime as ort
        except Exception:
            self.ort = None
        else:
            self.ort = ort

    def available(self) -> bool:
        return self.ort is not None

    def load_session(self, model_path: str | Path, providers: list[str] | None = None) -> object:
        if self.ort is None:
            raise OnnxRuntimeUnavailableError("onnxruntime is not installed")
        key = str(Path(model_path).resolve())
        if key not in self._sessions:
            self._sessions[key] = self.ort.InferenceSession(key, providers=providers or ["CPUExecutionProvider"])
        return self._sessions[key]

    def clear(self) -> None:
        self._sessions.clear()
