"""Hub de conexões WebSocket (broadcast por sala e por papel)."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Collection
from typing import Any, Literal
from fastapi import WebSocket

log = logging.getLogger(__name__)
Role = Literal["gm", "player"]
_ROLES = {"gm", "player"}

class Hub:
    def __init__(self, max_connections: int = 200, *, send_timeout: float = 5.0) -> None:
        self.max_connections = max_connections
        self.send_timeout = send_timeout
        self._clients: set[WebSocket] = set()
        self._pending: set[WebSocket] = set()
        self._roles: dict[WebSocket, str] = {}

    @property
    def count(self) -> int:
        return len(self._clients) + len(self._pending)
    def role_of(self, websocket: WebSocket) -> str | None:
        return self._roles.get(websocket)
    async def connect(self, websocket: WebSocket, *, role: Role = "player") -> bool:
        """Aceita a conexão se houver vaga. Retorna False se recusada."""
        if role not in _ROLES:
            raise ValueError(f"papel desconhecido: {role!r}")
        if self.count >= self.max_connections:
            await websocket.close(code=1013)  # try again later
            return False
        # Reserva a vaga antes do await: conexões simultâneas não furam
        # o teto enquanto o accept() não voltou.
        self._pending.add(websocket)
        try:
            await websocket.accept()
        except Exception:
            self._pending.discard(websocket)
            raise
        self._pending.discard(websocket)
        self._clients.add(websocket)
        self._roles[websocket] = role
        return True

    def disconnect(self, websocket: WebSocket) -> None:
        self._clients.discard(websocket)
        self._pending.discard(websocket)
        self._roles.pop(websocket, None)
    async def _send_data(self, websocket: WebSocket, data: str) -> bool:
        try:
            await asyncio.wait_for(websocket.send_text(data), timeout=self.send_timeout)
        except Exception:  # noqa: BLE001 - socket morto/lento não derruba os outros
            self.disconnect(websocket)
            return False
        return True
    async def send(self, websocket: WebSocket, message: dict[str, Any]) -> None:
        await self._send_data(websocket, json.dumps(message))
    async def broadcast(
        self,
        message: dict[str, Any],
        *,
        exclude: WebSocket | None = None,
        roles: Collection[str] | None = None,
    ) -> None:
        """Envia para todos ou apenas para conexões cujo papel esteja em `roles`."""
        data = json.dumps(message)
        targets = [
            websocket
            for websocket in list(self._clients)
            if websocket is not exclude
            and (roles is None or self._roles.get(websocket) in roles)
        ]
        # Concorrente com timeout por socket: um cliente lento não segura
        # a entrega pros outros nem quem chamou o broadcast.
        await asyncio.gather(
            *(self._send_data(websocket, data) for websocket in targets),
            return_exceptions=True,
        )
