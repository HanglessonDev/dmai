"""Módulo de iniciativa (fase 1 do ADR 0001) — exemplo de contrato.

Fronteira: só importa do core/registry; é dono da própria rota e do
próprio estado. Desativar o módulo desmonta as rotas e mantém os dados.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.core.registry import Module

PREFIX = "/api/modules/initiative"


class Entry(BaseModel):
    id: int
    name: str
    value: int


class EntryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    value: int = Field(ge=-100, le=1000)


class InitiativeState:
    def __init__(self) -> None:
        self._entries: list[Entry] = []
        self._next_id = 1
        self.turn = 0

    def list(self) -> list[Entry]:
        return sorted(self._entries, key=lambda entry: entry.value, reverse=True)

    def add(self, payload: EntryCreate) -> Entry:
        entry = Entry(id=self._next_id, name=payload.name, value=payload.value)
        self._next_id += 1
        self._entries.append(entry)
        return entry

    def remove(self, entry_id: int) -> bool:
        before = len(self._entries)
        self._entries = [entry for entry in self._entries if entry.id != entry_id]
        return len(self._entries) != before

    def next_turn(self) -> int | None:
        ordered = self.list()
        if not ordered:
            self.turn = 0
            return None
        self.turn = (self.turn + 1) % len(ordered)
        return self.turn


def register(app) -> None:  # noqa: ANN001 — contrato do registry: register(app)
    from fastapi import HTTPException

    state = InitiativeState()
    app.state.initiative = state

    @app.get(f"{PREFIX}/entries", tags=["initiative"])
    def list_entries() -> list[Entry]:
        return state.list()

    @app.post(f"{PREFIX}/entries", status_code=201, tags=["initiative"])
    def add_entry(payload: EntryCreate) -> Entry:
        return state.add(payload)

    @app.delete(f"{PREFIX}/entries/{{entry_id}}", tags=["initiative"])
    def remove_entry(entry_id: int) -> dict[str, bool]:
        if not state.remove(entry_id):
            raise HTTPException(status_code=404, detail="entrada não encontrada")
        return {"removed": True}

    @app.post(f"{PREFIX}/next", tags=["initiative"])
    def next_turn() -> dict[str, int | None]:
        return {"turn": state.next_turn()}


module = Module(
    name="initiative",
    version="0.1.0",
    provides=("initiative",),
    register=register,
    ui_slots={"bottom_bar": "initiative-bar", "ws": "initiative"},
)
