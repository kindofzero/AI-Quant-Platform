from __future__ import annotations
import asyncio
import json
from datetime import datetime
from typing import Any
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []
        self.message_history: list[dict[str, Any]] = []
        self._max_history = 200

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active_connections.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self.active_connections:
            self.active_connections.remove(ws)

    async def broadcast(self, msg_type: str, message: str = "", payload: dict[str, Any] | None = None) -> None:
        data = {
            "type": msg_type,
            "message": message,
            "payload": payload or {},
            "timestamp": datetime.now().isoformat(),
        }
        self.message_history.append(data)
        if len(self.message_history) > self._max_history:
            self.message_history = self.message_history[-self._max_history:]
        dead: list[WebSocket] = []
        for ws in self.active_connections:
            try:
                await ws.send_text(json.dumps(data, default=str))
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    def get_history(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.message_history[-limit:]


manager = ConnectionManager()
