"""Gateway de dados: autoriza, replaya ou executa, rate-limita, rola,
salva idempotência, audita e faz broadcast.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Literal, Protocol

from app.core.actors import Actor, ActionError
from app.core.audit import AuditLog
from app.core.idempotency import (
    IdempotencyStore,
    normalize_idempotency_key,
)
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
        idempotency: IdempotencyStore,
    ) -> None:
        self._service = service
        self._limiter = limiter
        self._hub = hub
        self._audit_log = audit_log
        self._idempotency = idempotency

    def _check_rate_limit(self, actor: Actor) -> None:
        if not self._limiter.allow(actor.rate_key):
            raise ActionError(
                "rate_limited",
                f"limite de rolagens atingido ({self._limiter.capacity} a cada {self._limiter.window_seconds:g}s)",
                status_code=429,
            )

    async def _execute(
        self,
        actor: Actor,
        *,
        formula: str,
        visibility: str,
        normalized_key: str | None,
        idem_args: dict[str, object],
    ) -> RollEnvelope:
        self._check_rate_limit(actor)
        envelope = await self._service.roll(
            formula,
            author=actor.author,
            visibility=visibility,
        )
        if normalized_key is not None:
            self._idempotency.save(
                client_id=actor.client_id,
                action="dice_roll",
                key=normalized_key,
                args=idem_args,
                response=envelope.model_dump(mode="json"),
            )
        return envelope

    async def _broadcast(
        self, envelope: RollEnvelope, request_id: object
    ) -> None:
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

    async def roll(
        self,
        actor: Actor,
        *,
        formula: str,
        visibility: Literal["public", "gm_only"] = "public",
        idempotency_key: str | None = None,
        request_id: object = None,
    ) -> RollEnvelope:
        raw_key = idempotency_key.strip() if isinstance(idempotency_key, str) else None

        entry_id = self._audit_log.start(
            actor,
            action="dice_roll",
            args={"formula": formula[:200], "visibility": visibility},
            idempotency_key=raw_key,
        )

        audit_closed = False
        try:
            if idempotency_key is not None and not isinstance(idempotency_key, str):
                raise ActionError(
                    "invalid_idempotency_key",
                    "chave de idempotência inválida",
                    status_code=400,
                )

            if visibility not in ("public", "gm_only"):
                raise ActionError(
                    "invalid_visibility", "visibilidade inválida", status_code=400
                )

            if visibility == "gm_only" and actor.role != "gm":
                raise ActionError(
                    "forbidden",
                    "somente o mestre pode fazer rolagens privadas",
                    status_code=403,
                )

            normalized_key = normalize_idempotency_key(idempotency_key)
            idem_args = {"formula": formula, "visibility": visibility}

            if normalized_key is None:
                envelope = await self._execute(
                    actor,
                    formula=formula,
                    visibility=visibility,
                    normalized_key=None,
                    idem_args=idem_args,
                )
                replayed = False
            else:
                async with self._idempotency.lock:
                    stored = self._idempotency.lookup(
                        client_id=actor.client_id,
                        action="dice_roll",
                        key=normalized_key,
                        args=idem_args,
                    )
                    if stored is not None:
                        envelope = RollEnvelope.model_validate(stored)
                        replayed = True
                    else:
                        envelope = await self._execute(
                            actor,
                            formula=formula,
                            visibility=visibility,
                            normalized_key=normalized_key,
                            idem_args=idem_args,
                        )
                        replayed = False

            if replayed:
                audit_closed = True
                self._audit_log.finish(
                    entry_id, status="replayed", result_ref=f"roll:{envelope.id}"
                )
                return envelope

            await self._broadcast(envelope, request_id)

        except ActionError as exc:
            if not audit_closed:
                self._audit_log.finish(entry_id, status="error", error_code=exc.code)
            raise
        except DiceError as exc:
            if not audit_closed:
                self._audit_log.finish(
                    entry_id, status="error", error_code=exc.code.value
                )
            raise
        except Exception:
            if not audit_closed:
                self._audit_log.finish(entry_id, status="error", error_code="internal")
            raise

        self._audit_log.finish(entry_id, status="ok", result_ref=f"roll:{envelope.id}")
        return envelope