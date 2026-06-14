from __future__ import annotations

from pathlib import Path

import numpy as np

from serving.onnx_runtime.session_manager import OnnxSessionManager


class OnnxInferenceService:
    def __init__(self, session_manager: OnnxSessionManager | None = None) -> None:
        self.session_manager = session_manager or OnnxSessionManager()

    def available(self) -> bool:
        return self.session_manager.available()

    def predict(self, model_path: str | Path, inputs: dict[str, np.ndarray], providers: list[str] | None = None) -> dict[str, np.ndarray]:
        session = self.session_manager.load_session(model_path, providers=providers)
        outputs = session.run(None, inputs)
        output_names = [item.name for item in session.get_outputs()]
        return {name: value for name, value in zip(output_names, outputs)}
