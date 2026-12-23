"""Iniciativa: turno sobrevive a add/remove; mutação REST é GM-only."""
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app.modules.initiative import EntryCreate, InitiativeState

def _state(*entries):
    state = InitiativeState()
    for name, value in entries:
        state.add(EntryCreate(name=name, value=value))
    return state

def _current_name(state):
    ordered = state.list()
    return ordered[state.turn].name if ordered else None

def test_tie_keeps_creation_order():
    state = _state(("Bia", 15), ("Ana", 15), ("Cid", 20))
    assert [entry.name for entry in state.list()] == ["Cid", "Bia", "Ana"]

def test_add_does_not_steal_or_shift_current_turn():
    state = _state(("Alaric", 19), ("Goblin", 12))
    state.turn = 1  # Goblin
    state.add(EntryCreate(name="Dragão", value=25))
    assert _current_name(state) == "Goblin"

def test_remove_before_current_keeps_current():
    state = _state(("Alaric", 19), ("Goblin", 12))
    state.turn = 1  # Goblin
    assert state.remove(1) is True  # Alaric, antes do atual
    assert state.turn == 0
    assert _current_name(state) == "Goblin"

def test_remove_current_passes_to_next_and_wraps_at_end():
    state = _state(("Alaric", 19), ("Goblin", 12), ("Orc", 10))
    state.turn = 1  # Goblin
    assert state.remove(2) is True
    assert _current_name(state) == "Orc"
    assert state.remove(3) is True  # Orc era o último e o atual
    assert _current_name(state) == "Alaric"

def test_remove_only_entry_resets_turn():
    state = _state(("Alaric", 19))
    assert state.remove(1) is True
    assert state.turn == 0
    assert state.next_turn() is None

def test_name_is_stripped_and_blank_is_rejected():
    assert EntryCreate(name="  Ana  ", value=10).name == "Ana"
    with pytest.raises(ValidationError):
        EntryCreate(name="   ", value=10)

def test_rest_mutations_require_gm(make_dice_app):
    client = TestClient(make_dice_app())
    assert client.get("/api/modules/initiative/entries").status_code == 200
    assert client.post(
        "/api/modules/initiative/entries", json={"name": "Ana", "value": 10}
    ).status_code == 403
    assert client.post("/api/modules/initiative/next").status_code == 403
    assert client.delete("/api/modules/initiative/entries/1").status_code == 403
    assert client.post("/api/auth/gm/setup", json={"password": "segredo"}).status_code == 200
    created = client.post(
        "/api/modules/initiative/entries", json={"name": "Ana", "value": 10}
    )
    assert created.status_code == 201
