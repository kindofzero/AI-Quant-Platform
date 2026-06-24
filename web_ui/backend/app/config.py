from __future__ import annotations
import os
from pathlib import Path
from pydantic_settings import BaseSettings


PROJECT_ROOT = Path(os.getenv("PROJECT_ROOT", str(Path(__file__).resolve().parents[3])))


class WebUIConfig(BaseSettings):
    host: str = "0.0.0.0"
    port: int = 8899
    project_root: Path = PROJECT_ROOT
    models_index_path: Path = PROJECT_ROOT / "models" / "model_number_index.json"
    models_catalog_dir: Path = PROJECT_ROOT / "models" / "catalog"
    models_versions_dir: Path = PROJECT_ROOT / "models" / "versions"
    logs_dir: Path = PROJECT_ROOT / "logs"
    python_exe: str = "python"
    main_script: Path = PROJECT_ROOT / "main.py"

    class Config:
        env_prefix = "WEBUI_"
        env_file = str(PROJECT_ROOT / "web_ui" / ".env")


settings = WebUIConfig()
