"""Gateway de iniciativa: autoriza, replaya ou executa, audita e faz broadcast."""

from __future__ import annotations

from collections.abc import Collection
from typing import Protocol

from app.core.actors import Actor, ActionError
from app.core.audit import AuditLog
from app.core.idempotency import IdempotencyStore, normalize_idempotency_key


class _Entry(Protocol):
    def model_dump(self) -> dict[str, object]: ...


class _State(Protocol):
    def next_turn(self) -> int | None: ...
    def list(self) -> list[_Entry]: ...


class _Broadcaster(Protocol):
    async def broadcast(
        self, message: dict[str, object], *, roles: Collection[str] | None = None
    ) -> None: ...


class InitiativeGateway:
    def __init__(
        self,
        state: _State,
        *,
        hub: _Broadcaster,
        audit_log: AuditLog,
        idempotency: IdempotencyStore,
    ) -> None:
        self._state = state
        self._hub = hub
        self._audit_log = audit_log
        self._idempotency = idempotency

    def _execute(
        self,
        actor: Actor,
        *,
        normalized_key: str | None,
    ) -> dict[str, int | None]:
        turn = self._state.next_turn()
        response = {"turn": turn}
        if normalized_key is not None:
            self._idempotency.save(
                client_id=actor.client_id,
                action="initiative_next",
                key=normalized_key,
                args={},
                response=response,
            )
        return response

    async def _broadcast(self, response: dict[str, int | None]) -> None:
        await self._hub.broadcast(
            {
                "type": "initiative.updated",
                "turn": response["turn"],
                "entries": [entry.model_dump() for entry in self._state.list()],
            },
            roles=None,
        )

    async def next_turn(
        self,
        actor: Actor,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, int | None]:
        raw_key = idempotency_key.strip() if isinstance(idempotency_key, str) else None

        entry_id = self._audit_log.start(
            actor,
            action="initiative_next",
            args={},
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

            if actor.role != "gm":
                raise ActionError(
                    "forbidden",
                    "somente o mestre altera a iniciativa",
                    status_code=403,
                )

            normalized_key = normalize_idempotency_key(idempotency_key)

            if normalized_key is None:
                response = self._execute(actor, normalized_key=None)
                replayed = False
            else:
                async with self._idempotency.lock:
                    stored = self._idempotency.lookup(
                        client_id=actor.client_id,
                        action="initiative_next",
                        key=normalized_key,
                        args={},
                    )
                    if stored is not None:
                        if not isinstance(stored.get("turn"), (int, type(None))):
                            raise RuntimeError("resposta de idempotência inválida")
                        response = {"turn": stored["turn"]}
                        replayed = True
                    else:
                        response = self._execute(actor, normalized_key=normalized_key)
                        replayed = False

            if replayed:
                audit_closed = True
                self._audit_log.finish(
                    entry_id, status="replayed", result_ref=f"turn:{response['turn']}"
                )
                return response

            await self._broadcast(response)

        except ActionError as exc:
            if not audit_closed:
                self._audit_log.finish(entry_id, status="error", error_code=exc.code)
            raise
        except Exception:
            if not audit_closed:
                self._audit_log.finish(entry_id, status="error", error_code="internal")
            raise

        self._audit_log.finish(entry_id, status="ok", result_ref=f"turn:{response['turn']}")
        return response
