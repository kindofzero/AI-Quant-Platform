from __future__ import annotations

from pathlib import Path

from serving.mamba2_wsl.client import Mamba2BridgeClient


class Mamba3BridgeClient(Mamba2BridgeClient):
    service_label = "Mamba-3 Linux"
    service_name = "mamba3_linux_bridge"
    service_module = "serving.mamba3_linux.server"
    launcher_pattern = "serving.mamba3_linux.server"
    start_lock_prefix = "mamba3_bridge"

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8766,
        distro: str = "Ubuntu-24.04",
        venv_path: str = "~/.venvs/mamba2_bot",
        workspace: str | Path | None = None,
        timeout_seconds: float = 3.0,
    ) -> None:
        super().__init__(
            host=host,
            port=port,
            distro=distro,
            venv_path=venv_path,
            workspace=workspace,
            timeout_seconds=timeout_seconds,
        )
