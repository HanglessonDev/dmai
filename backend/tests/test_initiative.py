"""Iniciativa: turno sobrevive a add/remove; mutação REST é GM-only."""
import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.actors import Actor, ActionError, mcp_actor
from app.core.audit import MemoryAuditLog
from app.core.idempotency import MemoryIdempotencyStore
from app.modules.initiative import EntryCreate, InitiativeGateway, InitiativeState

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


# --- Gateway tests ---


class FakeHub:
    def __init__(self) -> None:
        self.calls: list[tuple[dict[str, Any], set[str] | None]] = []

    async def broadcast(self, message: dict[str, Any], *, roles: set[str] | None = None) -> None:
        self.calls.append((message, roles))


def _make_state_with_entries():
    """Estado com A=10, B=5, turno inicial 0."""
    state = InitiativeState()
    state.add(EntryCreate(name="A", value=10))
    state.add(EntryCreate(name="B", value=5))
    return state


def _gm_actor(client_id: str = "gm-agent") -> Actor:
    return mcp_actor(client_id, "gm", "gm")


def _player_actor(client_id: str = "player-agent") -> Actor:
    return mcp_actor(client_id, "player", "player")


def run_async(coro):
    return asyncio.run(coro)


def test_gateway_gm_advances_and_broadcasts():
    state = _make_state_with_entries()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = InitiativeGateway(state, hub=hub, audit_log=audit, idempotency=idempotency)
    gm = _gm_actor()

    response = run_async(gateway.next_turn(gm))

    assert response == {"turn": 1}
    assert len(hub.calls) == 1
    msg, roles = hub.calls[0]
    assert roles is None
    assert msg["type"] == "initiative.updated"
    assert msg["turn"] == 1
    assert [entry["name"] for entry in msg["entries"]] == ["A", "B"]

    recent = audit.recent(1)
    assert len(recent) == 1
    entry = recent[0]
    assert entry.status == "ok"
    assert entry.action == "initiative_next"
    assert entry.result_ref == "turn:1"


def test_gateway_player_forbidden():
    state = _make_state_with_entries()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = InitiativeGateway(state, hub=hub, audit_log=audit, idempotency=idempotency)
    player = _player_actor()

    try:
        run_async(gateway.next_turn(player))
        assert False, "esperava ActionError"
    except ActionError as exc:
        assert exc.code == "forbidden"
        assert exc.status_code == 403

    assert state.turn == 0
    assert len(hub.calls) == 0

    recent = audit.recent(1)
    assert recent[0].status == "error"
    assert recent[0].error_code == "forbidden"


def test_gateway_replay_same_key_no_double_advance():
    state = _make_state_with_entries()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = InitiativeGateway(state, hub=hub, audit_log=audit, idempotency=idempotency)
    gm = _gm_actor()

    response1 = run_async(gateway.next_turn(gm, idempotency_key="next-1"))
    response2 = run_async(gateway.next_turn(gm, idempotency_key="next-1"))

    assert response1 == {"turn": 1}
    assert response2 == {"turn": 1}
    assert state.turn == 1
    assert len(hub.calls) == 1

    recent = audit.recent(2)
    statuses = [e.status for e in recent]
    assert "ok" in statuses
    assert "replayed" in statuses


def test_gateway_blank_key_no_idempotency():
    state = _make_state_with_entries()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = InitiativeGateway(state, hub=hub, audit_log=audit, idempotency=idempotency)
    gm = _gm_actor()

    response1 = run_async(gateway.next_turn(gm, idempotency_key="   "))
    response2 = run_async(gateway.next_turn(gm, idempotency_key="   "))

    assert response1 == {"turn": 1}
    assert response2 == {"turn": 0}  # volta ao início com 2 entradas
    assert state.turn == 0
    assert len(hub.calls) == 2

    recent = audit.recent(2)
    assert all(e.status == "ok" for e in recent)
    assert not any(e.status == "replayed" for e in recent)


def test_gateway_empty_state():
    state = InitiativeState()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = InitiativeGateway(state, hub=hub, audit_log=audit, idempotency=idempotency)
    gm = _gm_actor()

    response = run_async(gateway.next_turn(gm))

    assert response == {"turn": None}
    assert len(hub.calls) == 1
    msg, roles = hub.calls[0]
    assert msg["type"] == "initiative.updated"
    assert msg["turn"] is None
    assert msg["entries"] == []

    recent = audit.recent(1)
    assert recent[0].status == "ok"
    assert recent[0].result_ref == "turn:None"


def test_gateway_invalid_long_key():
    state = _make_state_with_entries()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = InitiativeGateway(state, hub=hub, audit_log=audit, idempotency=idempotency)
    gm = _gm_actor()

    long_key = "x" * 129
    try:
        run_async(gateway.next_turn(gm, idempotency_key=long_key))
        assert False, "esperava ActionError"
    except ActionError as exc:
        assert exc.code == "invalid_idempotency_key"
        assert exc.status_code == 400

    assert state.turn == 0
    assert len(hub.calls) == 0

    recent = audit.recent(1)
    assert recent[0].status == "error"
    assert recent[0].error_code == "invalid_idempotency_key"


def test_gateway_same_key_different_client_no_replay():
    state = _make_state_with_entries()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = InitiativeGateway(state, hub=hub, audit_log=audit, idempotency=idempotency)
    gm1 = _gm_actor("gm-agent-1")
    gm2 = _gm_actor("gm-agent-2")

    response1 = run_async(gateway.next_turn(gm1, idempotency_key="next-1"))
    response2 = run_async(gateway.next_turn(gm2, idempotency_key="next-1"))

    assert response1 == {"turn": 1}
    assert response2 == {"turn": 0}  # segundo GM avança de novo
    assert state.turn == 0
    assert len(hub.calls) == 2

    recent = audit.recent(2)
    assert all(e.status == "ok" for e in recent)
    assert not any(e.status == "replayed" for e in recent)


def test_gateway_concurrency_same_key_advances_once():
    state = _make_state_with_entries()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = InitiativeGateway(state, hub=hub, audit_log=audit, idempotency=idempotency)
    gm = _gm_actor()

    async def run_both():
        return await asyncio.gather(
            gateway.next_turn(gm, idempotency_key="next-1"),
            gateway.next_turn(gm, idempotency_key="next-1"),
        )

    response1, response2 = run_async(run_both())

    assert response1 == {"turn": 1}
    assert response2 == {"turn": 1}
    assert state.turn == 1
    assert len(hub.calls) == 1

    recent = audit.recent(2)
    statuses = [e.status for e in recent]
    assert "ok" in statuses
    assert "replayed" in statuses


# --- REST via gateway tests ---


def _connect(client):
    ws = client.websocket_connect("/ws")
    connection = ws.__enter__()
    assert connection.receive_json()["type"] == "welcome"
    return ws, connection


def test_rest_gm_advances_and_broadcasts(make_dice_app):
    client = TestClient(make_dice_app())
    # Adiciona duas entradas como GM
    client.post("/api/auth/gm/setup", json={"password": "segredo"})
    client.post("/api/modules/initiative/entries", json={"name": "A", "value": 10})
    client.post("/api/modules/initiative/entries", json={"name": "B", "value": 5})

    ws_ctx, ws = _connect(client)
    try:
        resp = client.post("/api/modules/initiative/next")
        assert resp.status_code == 200
        assert resp.json() == {"turn": 1}

        broadcast = ws.receive_json()
        assert broadcast["type"] == "initiative.updated"
        assert broadcast["turn"] == 1
        assert [entry["name"] for entry in broadcast["entries"]] == ["A", "B"]
    finally:
        ws_ctx.__exit__(None, None, None)


def test_rest_player_forbidden_no_advance(make_dice_app):
    client = TestClient(make_dice_app())
    # Adiciona duas entradas como GM
    client.post("/api/auth/gm/setup", json={"password": "segredo"})
    client.post("/api/modules/initiative/entries", json={"name": "A", "value": 10})
    client.post("/api/modules/initiative/entries", json={"name": "B", "value": 5})

    # Player tenta avançar sem auth GM - novo client sem cookies
    player_client = TestClient(make_dice_app())
    resp = player_client.post("/api/modules/initiative/next")
    assert resp.status_code == 403
    detail = resp.json()
    assert detail["detail"]["code"] == "forbidden"

    # GM avança e deve ser turno 1 (player não avançou)
    resp = client.post("/api/modules/initiative/next")
    assert resp.status_code == 200
    assert resp.json() == {"turn": 1}


def test_rest_gm_empty_state(make_dice_app):
    client = TestClient(make_dice_app())
    client.post("/api/auth/gm/setup", json={"password": "segredo"})

    resp = client.post("/api/modules/initiative/next")
    assert resp.status_code == 200
    assert resp.json() == {"turn": None}
