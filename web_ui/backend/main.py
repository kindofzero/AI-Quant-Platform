from __future__ import annotations
import json
import time
from pathlib import Path
from typing import Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings
from app.schemas import (
    ModelRecord, ModelDetail, TrainingRequest, TrainingStatus,
    SystemStatus, WSMessage,
)
from app.adapters import (
    list_models, get_model_detail, get_system_status,
    list_log_files, read_log_tail,
)
from app.ws_manager import manager
from app.train_runner import runner

_start_time = time.time()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    if runner.is_running():
        await runner.stop()


app = FastAPI(
    title="AI Quant Platform — Web UI",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = settings.project_root / "web_ui" / "frontend" / "dist"


@app.get("/api/system")
async def api_system_status() -> dict[str, Any]:
    status = get_system_status()
    status["training_status"] = runner.status.status
    status["uptime_seconds"] = round(time.time() - _start_time, 1)
    return status


@app.get("/api/models")
async def api_list_models(
    kind: str | None = Query(None, description="active, archived, or None for all"),
) -> list[dict[str, Any]]:
    models = list_models()
    if kind == "active":
        models = [m for m in models if m.kind == "active"]
    elif kind == "archived":
        models = [m for m in models if m.kind == "archived"]
    return [m.model_dump() for m in models]


@app.get("/api/models/{display_id}")
async def api_model_detail(display_id: str) -> dict[str, Any]:
    detail = get_model_detail(display_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Model {display_id} not found")
    return detail.model_dump()


@app.get("/api/models/{display_id}/components")
async def api_model_components(display_id: str) -> list[dict[str, Any]]:
    detail = get_model_detail(display_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Model {display_id} not found")
    return detail.components


@app.get("/api/logs")
async def api_list_logs() -> list[dict[str, Any]]:
    return list_log_files()


@app.get("/api/logs/{filename}")
async def api_read_log(filename: str, lines: int = 200) -> dict[str, str]:
    return {"content": read_log_tail(filename, lines)}


@app.post("/api/training/start")
async def api_start_training(req: TrainingRequest) -> dict[str, Any]:
    result = await runner.start(req.model_dump())
    return result.model_dump()


@app.post("/api/training/stop")
async def api_stop_training() -> dict[str, Any]:
    result = await runner.stop()
    return result.model_dump()


@app.get("/api/training/status")
async def api_training_status() -> dict[str, Any]:
    return runner.status.model_dump()


@app.delete("/api/models/{display_id}")
async def api_delete_model(display_id: str) -> dict[str, str]:
    from app.adapters import load_model_index
    index = load_model_index()
    records = index.get("records", {})
    to_delete = []
    for key, rec in records.items():
        if not isinstance(rec, dict):
            continue
        if rec.get("display_id") != display_id:
            continue
        status_file = Path(rec.get("status_file", ""))
        if status_file.exists():
            version_root = status_file.parent
            if "versions" in str(version_root).lower():
                import shutil
                shutil.rmtree(version_root, ignore_errors=True)
        to_delete.append(key)
    for key in to_delete:
        del records[key]
    index_path = settings.models_index_path
    index_path.write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"message": f"Deleted {display_id}", "deleted_keys": len(to_delete)}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await manager.connect(ws)
    try:
        history = manager.get_history(20)
        for msg in history:
            await ws.send_text(json.dumps(msg, default=str))
        while True:
            data = await ws.receive_text()
            if data == "ping":
                await ws.send_text(json.dumps({"type": "pong", "timestamp": time.time()}))
    except WebSocketDisconnect:
        manager.disconnect(ws)
    except Exception:
        manager.disconnect(ws)


if FRONTEND_DIR.exists() and (FRONTEND_DIR / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        file_path = FRONTEND_DIR / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(FRONTEND_DIR / "index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
        log_level="info",
    )
