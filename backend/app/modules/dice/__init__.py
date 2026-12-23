"""Módulo de dados (spec 0001): rolagem server-authoritative, histórico e verificação.

Fronteira: importa apenas de `app.core.registry` e do próprio pacote. O
resultado é sempre decidido no servidor; o frontend só exibe o record.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket

from app.core.auth import ROLE_GM, request_is_gm
from app.core.registry import Module

from .engine import Engine
from .limits import RateLimiter, parse_rate_limit
from .models import DiceError, DiceErrorCode, RollEnvelope, RollRequest, VerifyResponse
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

    @app.post(f"{PREFIX}/roll", tags=["dice"])
    async def roll(payload: RollRequest, request: Request) -> RollEnvelope:
        try:
            if payload.visibility == "gm_only" and not request_is_gm(request):
                raise DiceError(
                    DiceErrorCode.INVALID_VISIBILITY,
                    "somente o mestre pode fazer rolagens privadas",
                )
            return await service.roll(
                payload.expr,
                author=payload.author,
                visibility=payload.visibility,
            )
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
        if not limiter.allow(id(websocket)):
            await app.state.hub.send(
                websocket,
                {
                    "type": "dice.error",
                    "request_id": request_id,
                    "code": DiceErrorCode.RATE_LIMITED.value,
                    "message": f"limite de rolagens atingido ({capacity} a cada {window:g}s)",
                    "position": None,
                },
            )
            return
        visibility = str(payload.get("visibility") or "public")
        if visibility == "gm_only" and app.state.hub.role_of(websocket) != ROLE_GM:
            await app.state.hub.send(
                websocket,
                {
                    "type": "dice.error",
                    "request_id": request_id,
                    "code": DiceErrorCode.INVALID_VISIBILITY.value,
                    "message": "somente o mestre pode fazer rolagens privadas",
                    "position": None,
                },
            )
            return
        try:
            envelope = await service.roll(
                str(payload.get("expr") or ""),
                author=payload.get("author"),
                visibility=visibility,
            )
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
                    "code": DiceErrorCode.INTERNAL.value,
                    "message": "erro interno ao rolar",
                    "position": None,
                },
            )
            return
        await app.state.hub.broadcast(
            {
                "type": "dice.result",
                "request_id": request_id,
                "author": envelope.author,
                "visibility": envelope.visibility,
                "roll": envelope.model_dump(mode="json"),
            },
            roles={ROLE_GM} if envelope.visibility == "gm_only" else None,
        )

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
__all__ = ["DiceError", "DiceService", "RollEnvelope", "module"]
