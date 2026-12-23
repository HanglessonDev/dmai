"""Gateway de dados: autoriza, rate-limita, rola, audita e faz broadcast.

Sem idempotência nesta sessão (S08). S09 adiciona replay/conflito.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Literal, Protocol

from app.core.actors import Actor, ActionError
from app.core.audit import AuditLog
from .models import DiceError, RollEnvelope


class _Broadcaster(Protocol):
    async def broadcast(
        self, message: dict[str, object], *, roles: Collection[str] | None = None
    ) -> None: ...


class _Limiter(Protocol):
    capacity: int
    window_seconds: float

    def allow(self, key: str) -> bool: ...


class _Service(Protocol):
    async def roll(
        self, formula: str, *, author: str, visibility: str
    ) -> RollEnvelope: ...


class DiceGateway:
    def __init__(
        self,
        service: _Service,
        *,
        limiter: _Limiter,
        hub: _Broadcaster,
        audit_log: AuditLog,
    ) -> None:
        self._service = service
        self._limiter = limiter
        self._hub = hub
        self._audit_log = audit_log

    async def roll(
        self,
        actor: Actor,
        *,
        formula: str,
        visibility: Literal["public", "gm_only"] = "public",
        request_id: object = None,
    ) -> RollEnvelope:
        entry_id = self._audit_log.start(
            actor,
            action="dice_roll",
            args={"formula": formula[:200], "visibility": visibility},
        )

        if visibility not in ("public", "gm_only"):
            self._audit_log.finish(entry_id, status="error", error_code="invalid_visibility")
            raise ActionError("invalid_visibility", "visibilidade inválida", status_code=400)

        if visibility == "gm_only" and actor.role != "gm":
            self._audit_log.finish(entry_id, status="error", error_code="forbidden")
            raise ActionError(
                "forbidden", "somente o mestre pode fazer rolagens privadas", status_code=403
            )

        if not self._limiter.allow(actor.rate_key):
            self._audit_log.finish(entry_id, status="error", error_code="rate_limited")
            raise ActionError(
                "rate_limited",
                f"limite de rolagens atingido ({self._limiter.capacity} a cada {self._limiter.window_seconds:g}s)",
                status_code=429,
            )

        try:
            envelope = await self._service.roll(
                formula,
                author=actor.author,
                visibility=visibility,
            )
        except ActionError:
            raise
        except DiceError as exc:
            self._audit_log.finish(entry_id, status="error", error_code=exc.code.value)
            raise
        except Exception:
            self._audit_log.finish(entry_id, status="error", error_code="internal")
            raise

        await self._hub.broadcast(
            {
                "type": "dice.result",
                "request_id": request_id,
                "author": envelope.author,
                "visibility": envelope.visibility,
                "roll": envelope.model_dump(mode="json"),
            },
            roles={"gm"} if envelope.visibility == "gm_only" else None,
        )

        self._audit_log.finish(entry_id, status="ok", result_ref=f"roll:{envelope.id}")
        return envelope