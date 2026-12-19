"""Dispatcher de eventos WebSocket por tabela (ADR 0001, item 8)."""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from fastapi import FastAPI, WebSocket

log = logging.getLogger(__name__)

Handler = Callable[[dict[str, Any], WebSocket, FastAPI], Awaitable[None]]


class EventDispatcher:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = {}

    def on(self, event_type: str, handler: Handler) -> None:
        self._handlers.setdefault(event_type, []).append(handler)

    def handles(self, event_type: str) -> bool:
        return bool(self._handlers.get(event_type))

    async def dispatch(
        self, event_type: str, payload: dict[str, Any], websocket: WebSocket, app: FastAPI
    ) -> None:
        handlers = self._handlers.get(event_type, [])
        if not handlers:
            log.debug("evento WS sem handler: %r", event_type)
            return
        for handler in handlers:
            await handler(payload, websocket, app)
