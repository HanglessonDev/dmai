"""Aplicação FastAPI do Caverna VTT.

Ponto de entrada: `uvicorn app.main:app --reload`
"""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings, get_settings
from app.core.audit import make_audit_log
from app.core.auth import AUTH_COOKIE, ROLE_GM, ROLE_PLAYER, AuthService, register_auth_routes
from app.core.events import EventDispatcher
from app.core.idempotency import make_idempotency_store
from app.core.registry import Registry, build_registry
from app.modules import dice, initiative, mcp
from app.ws import Hub

log = logging.getLogger(__name__)


def default_modules():
    return [initiative.module, dice.module, mcp.module]


def register_builtin_events(dispatcher: EventDispatcher) -> None:
    async def on_chat(payload: dict, websocket: WebSocket, app: FastAPI) -> None:
        text = str(payload.get("text", "")).strip()[:2000]
        if not text:
            return
        author = str(payload.get("author") or "Jogador").strip()[:80] or "Jogador"
        await app.state.hub.broadcast(
            {"type": "chat", "text": text, "author": author}
        )

    async def on_ping(payload: dict, websocket: WebSocket, app: FastAPI) -> None:
        await app.state.hub.send(websocket, {"type": "pong"})

    dispatcher.on("chat", on_chat)
    dispatcher.on("ping", on_ping)


def mount_frontend(app: FastAPI, dist: Path) -> None:
    """Serve o build estático do Svelte com fallback de SPA."""
    if not dist.is_dir():
        @app.get("/", include_in_schema=False)
        def missing_frontend() -> JSONResponse:
            return JSONResponse(
                {"detail": "frontend não buildado — rode `npm run build` em frontend/"},
                status_code=503,
            )
        return

    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    dist_root = dist.resolve()
    index = dist_root / "index.html"

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="rota não encontrada")
        candidate = (dist_root / full_path).resolve()
        if dist_root in candidate.parents and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index)


def create_app(settings: Settings | None = None, registry: Registry | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        manager = getattr(app.state, "mcp_session_manager", None)
        if manager is None:
            yield
            return
        async with manager.run():
            yield

    app = FastAPI(title="Caverna VTT", version="0.1.0", lifespan=lifespan)

    app.state.settings = settings
    app.state.hub = Hub(max_connections=settings.max_connections)
    app.state.auth = AuthService(settings.database_url)
    app.state.audit_log = make_audit_log(settings.database_url)
    app.state.idempotency = make_idempotency_store(settings.database_url)
    app.state.dispatcher = dispatcher = EventDispatcher()
    register_builtin_events(dispatcher)
    register_auth_routes(app, app.state.auth)

    registry = registry or build_registry(default_modules())
    registry.mount(app, settings.enabled_modules)

    @app.get("/api/health", tags=["core"])
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "modules": app.state.mounted_modules,
            "connections": app.state.hub.count,
        }

    @app.get("/api/config", tags=["core"])
    def public_config() -> dict[str, object]:
        return {"dice_3d": settings.dice_3d}

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        hub: Hub = app.state.hub
        is_gm = app.state.auth.is_gm_token(websocket.cookies.get(AUTH_COOKIE))
        if not await hub.connect(websocket, role=ROLE_GM if is_gm else ROLE_PLAYER):
            return
        try:
            await hub.send(websocket, {"type": "welcome", "text": "Conectado ao servidor."})
            while True:
                raw = await websocket.receive_text()
                try:
                    payload = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if not isinstance(payload, dict):
                    continue
                event_type = payload.get("type")
                if isinstance(event_type, str):
                    await dispatcher.dispatch(event_type, payload, websocket, app)
        except WebSocketDisconnect:
            pass
        finally:
            hub.disconnect(websocket)

    mount_frontend(app, settings.frontend_dist)
    return app


app = create_app()
