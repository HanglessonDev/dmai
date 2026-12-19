"""Hub de conexões WebSocket (broadcast por sala)."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import WebSocket

log = logging.getLogger(__name__)


class Hub:
    def __init__(self, max_connections: int = 200) -> None:
        self.max_connections = max_connections
        self._clients: set[WebSocket] = set()

    @property
    def count(self) -> int:
        return len(self._clients)

    async def connect(self, websocket: WebSocket) -> bool:
        """Aceita a conexão se houver vaga. Retorna False se recusada."""
        if self.count >= self.max_connections:
            await websocket.close(code=1013)  # try again later
            return False
        await websocket.accept()
        self._clients.add(websocket)
        return True

    def disconnect(self, websocket: WebSocket) -> None:
        self._clients.discard(websocket)

    async def send(self, websocket: WebSocket, message: dict[str, Any]) -> None:
        try:
            await websocket.send_text(json.dumps(message))
        except Exception:  # noqa: BLE001 — socket morto não pode derrubar o request
            self.disconnect(websocket)

    async def broadcast(self, message: dict[str, Any], *, exclude: WebSocket | None = None) -> None:
        data = json.dumps(message)
        dead: list[WebSocket] = []
        for websocket in list(self._clients):
            if websocket is exclude:
                continue
            try:
                await websocket.send_text(data)
            except Exception:  # noqa: BLE001
                dead.append(websocket)
        for websocket in dead:
            self.disconnect(websocket)
