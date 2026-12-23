"""Módulo de dados (spec 0001): rolagem server-authoritative, histórico e verificação.

Fronteira: importa apenas de `app.core.registry` e do próprio pacote. O
resultado é sempre decidido no servidor; o frontend só exibe o record.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket

from app.core.actors import ActionError, rest_actor, ws_actor
from app.core.auth import request_is_gm
from app.core.registry import Module

from .engine import Engine
from .gateway import DiceGateway
from .limits import RateLimiter, parse_rate_limit
from .models import DiceError, RollEnvelope, RollRequest, VerifyResponse
from .service import DiceService
from .store import make_store

PREFIX = "/api/modules/dice"
log = logging.getLogger(__name__)


def register(app: FastAPI) -> None:  # noqa: ANN001 - contrato do registry: register(app)
    settings = app.state.settings
    store = make_store(settings.database_url)
    service = DiceService(
        store,
        engine=Engine(max_dice=settings.dice_max_dice),
    )
    app.state.dice = service

    capacity, window = parse_rate_limit(settings.dice_rate_limit)
    limiter = RateLimiter(capacity, window)
    dispatcher = app.state.dispatcher

    # Cria o gateway e expõe para outros módulos (ex.: MCP em S13+)
    gateway = DiceGateway(
        service,
        limiter=limiter,
        hub=app.state.hub,
        audit_log=app.state.audit_log,
        idempotency=app.state.idempotency,
    )
    app.state.dice_gateway = gateway

    @app.post(f"{PREFIX}/roll", tags=["dice"])
    async def roll(payload: RollRequest, request: Request) -> RollEnvelope:
        try:
            role = "gm" if request_is_gm(request) else "player"
            host = request.client.host if request.client else None
            actor = rest_actor(role, payload.author, host)
            return await gateway.roll(
                actor,
                formula=payload.expr,
                visibility=payload.visibility,
            )
        except ActionError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.to_payload()) from exc
        except DiceError as exc:
            raise HTTPException(status_code=400, detail=exc.to_payload()) from exc

    @app.get(f"{PREFIX}/rolls", tags=["dice"])
    async def history(
        request: Request,
        limit: int = Query(50, ge=1, le=200),
        before_id: int | None = Query(None, ge=1),
    ) -> list[RollEnvelope]:
        return await service.history(
            limit=limit,
            before_id=before_id,
            include_private=request_is_gm(request),
        )

    @app.get(f"{PREFIX}/rolls/{{roll_id}}", tags=["dice"])
    async def get_roll(roll_id: int, request: Request) -> RollEnvelope:
        found = await service.get(roll_id, include_private=request_is_gm(request))
        if found is None:
            raise HTTPException(status_code=404, detail="rolagem não encontrada")
        return found

    @app.get(f"{PREFIX}/rolls/{{roll_id}}/verify", tags=["dice"])
    async def verify_roll(roll_id: int, request: Request) -> VerifyResponse:
        result = await service.verify(roll_id, include_private=request_is_gm(request))
        if result is None:
            raise HTTPException(status_code=404, detail="rolagem não encontrada")
        return result

    @app.get(f"{PREFIX}/packs", tags=["dice"])
    async def packs() -> dict[str, Any]:
        return service.info()

    async def on_dice_roll(
        payload: dict[str, Any],
        websocket: WebSocket,
        app: FastAPI,
    ) -> None:
        request_id = payload.get("request_id")
        role = app.state.hub.role_of(websocket) or "player"
        actor = ws_actor(role, payload.get("author"), str(id(websocket)))
        try:
            await gateway.roll(
                actor,
                formula=str(payload.get("expr") or ""),
                visibility=str(payload.get("visibility") or "public"),
                request_id=request_id,
            )
        except ActionError as exc:
            await app.state.hub.send(
                websocket,
                {"type": "dice.error", "request_id": request_id, **exc.to_payload()},
            )
            return
        except DiceError as exc:
            await app.state.hub.send(
                websocket,
                {"type": "dice.error", "request_id": request_id, **exc.to_payload()},
            )
            return
        except Exception:  # noqa: BLE001 - socket não pode derrubar o servidor
            log.exception("falha interna ao rolar dados")
            await app.state.hub.send(
                websocket,
                {
                    "type": "dice.error",
                    "request_id": request_id,
                    "code": "internal",
                    "message": "erro interno ao rolar",
                    "position": None,
                },
            )
            return

    dispatcher.on("dice.roll", on_dice_roll)


module = Module(
    name="dice",
    version="0.1.0",
    depends_on=(),
    provides=("dice",),
    register=register,
    ui_slots={"bottom_bar": "dice-bar", "right_panel": "roll-feed", "ws": "dice"},
)

# API pública do módulo para outros módulos (ex.: MCP). Importar daqui,
# nunca de submódulos internos como .models/.service.
__all__ = ["DiceError", "DiceGateway", "DiceService", "RollEnvelope", "module"]
