"""Módulo de iniciativa (fase 1 do ADR 0001) — exemplo de contrato.

Fronteira: só importa do core/registry; é dono da própria rota e do
próprio estado. Desativar o módulo desmonta as rotas e mantém os dados.
"""

from __future__ import annotations

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from app.core.auth import request_is_gm
from app.core.actors import ActionError, rest_actor
from app.core.registry import Module
from .gateway import InitiativeGateway

PREFIX = "/api/modules/initiative"


class Entry(BaseModel):
    id: int
    name: str
    value: int


class EntryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    value: int = Field(ge=-100, le=1000, strict=True)
    @field_validator("name", mode="before")
    @classmethod
    def _strip_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class InitiativeState:
    def __init__(self) -> None:
        self._entries: list[Entry] = []
        self._next_id = 1
        self.turn = 0

    def list(self) -> list[Entry]:
        # Empate de valor: ordem de criação (id), estável entre chamadas.
        return sorted(self._entries, key=lambda entry: (-entry.value, entry.id))
    def _current_id(self) -> int | None:
        ordered = self.list()
        if not ordered:
            return None
        return ordered[self.turn % len(ordered)].id
    def _restore_turn(self, current_id: int | None) -> None:
        ordered = self.list()
        if current_id is None or not ordered:
            self.turn = 0
            return
        for index, entry in enumerate(ordered):
            if entry.id == current_id:
                self.turn = index
                return
        self.turn = min(self.turn, len(ordered) - 1)
    def add(self, payload: EntryCreate) -> Entry:
        current_id = self._current_id()
        entry = Entry(id=self._next_id, name=payload.name, value=payload.value)
        self._next_id += 1
        self._entries.append(entry)
        # Entrar no meio da ordem não rouba nem desloca o turno atual.
        self._restore_turn(current_id)
        return entry
    def remove(self, entry_id: int) -> bool:
        ordered = self.list()
        removed_index = next(
            (index for index, entry in enumerate(ordered) if entry.id == entry_id),
            None,
        )
        if removed_index is None:
            return False
        current_id = self._current_id()
        self._entries = [entry for entry in self._entries if entry.id != entry_id]
        if not self._entries:
            self.turn = 0
        elif current_id == entry_id:
            # Quem sai era o atual: o próximo da ordem assume; se era o
            # último, volta pro primeiro.
            self.turn = removed_index % len(self._entries)
        else:
            self._restore_turn(current_id)
        return True
    def next_turn(self) -> int | None:
        ordered = self.list()
        if not ordered:
            self.turn = 0
            return None
        self.turn = ((self.turn % len(ordered)) + 1) % len(ordered)
        return self.turn


def register(app) -> None:  # noqa: ANN001 — contrato do registry: register(app)
    state = InitiativeState()
    app.state.initiative = state
    app.state.initiative_gateway = InitiativeGateway(
        state,
        hub=app.state.hub,
        audit_log=app.state.audit_log,
        idempotency=app.state.idempotency,
    )
    def require_gm(request: Request) -> None:
        # Leitura é pública pra mesa; mutar combate é do mestre. Sem
        # identidade de jogador/assento, não há como autorizar "o dono"
        # de uma entrada, então o default seguro é GM-only.
        if not request_is_gm(request):
            raise HTTPException(
                status_code=403,
                detail={"code": "forbidden", "message": "somente o mestre altera a iniciativa"},
            )
    @app.get(f"{PREFIX}/entries", tags=["initiative"])
    def list_entries() -> list[Entry]:
        return state.list()

    @app.post(f"{PREFIX}/entries", status_code=201, tags=["initiative"])
    def add_entry(payload: EntryCreate, request: Request) -> Entry:
        require_gm(request)
        return state.add(payload)
    @app.delete(f"{PREFIX}/entries/{{entry_id}}", tags=["initiative"])
    def remove_entry(entry_id: int, request: Request) -> dict[str, bool]:
        require_gm(request)
        if not state.remove(entry_id):
            raise HTTPException(status_code=404, detail="entrada não encontrada")
        return {"removed": True}

    @app.post(f"{PREFIX}/next", tags=["initiative"])
    async def next_turn(request: Request) -> dict[str, int | None]:
        role = "gm" if request_is_gm(request) else "player"
        host = request.client.host if request.client else None
        actor = rest_actor(role, None, host)
        try:
            return await app.state.initiative_gateway.next_turn(actor)
        except ActionError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail=exc.to_payload(),
            ) from exc


module = Module(
    name="initiative",
    version="0.1.0",
    provides=("initiative",),
    register=register,
    ui_slots={"bottom_bar": "initiative-bar", "ws": "initiative"},
)

__all__ = ["Entry", "EntryCreate", "InitiativeGateway", "InitiativeState", "module"]
