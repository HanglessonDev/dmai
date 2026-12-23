"""Testes do ator e do erro de ação compartilhados (spec 0003, S01)."""

import pytest

from app.core.actors import (
    ActionError,
    Actor,
    mcp_actor,
    rest_actor,
    ws_actor,
)


def test_mcp_actor_derives_author_and_rate_key():
    actor = mcp_actor("agente-1", "seat-1", "gm")
    assert actor == Actor(
        client_id="agente-1",
        seat_id="seat-1",
        role="gm",
        transport="mcp",
        author="agente-1",
        rate_key="mcp:agente-1",
    )


@pytest.mark.parametrize("role", ["gm", "player"])
def test_rest_actor_builds_ids_and_rate_key(role):
    actor = rest_actor(role, "Ana", "127.0.0.1")
    assert actor.client_id == f"web-{role}"
    assert actor.seat_id == f"web-{role}"
    assert actor.role == role
    assert actor.transport == "rest"
    assert actor.author == "Ana"
    assert actor.rate_key == f"rest:{role}:127.0.0.1"


@pytest.mark.parametrize("role", ["gm", "player"])
def test_rest_actor_empty_host_becomes_unknown(role):
    assert rest_actor(role, "Ana", None).rate_key == f"rest:{role}:unknown"
    assert rest_actor(role, "Ana", "  ").rate_key == f"rest:{role}:unknown"


def test_empty_author_becomes_jogador():
    assert rest_actor("player", "", "localhost").author == "Jogador"
    assert rest_actor("player", None, "localhost").author == "Jogador"
    assert ws_actor("player", "   ", "conn-1").author == "Jogador"


def test_long_author_is_truncated_to_80_chars():
    long_author = "a" * 100
    assert rest_actor("gm", long_author, "localhost").author == "a" * 80
    assert ws_actor("gm", long_author, "conn-1").author == "a" * 80


def test_ws_actor_uses_connection_id_in_rate_key():
    actor = ws_actor("player", "  Bia  ", "conn-42")
    assert actor.client_id == "ws-player"
    assert actor.seat_id == "ws-player"
    assert actor.role == "player"
    assert actor.transport == "ws"
    assert actor.author == "Bia"
    assert actor.rate_key == "ws:conn-42"


@pytest.mark.parametrize("role", ["admin", ""])
def test_invalid_role_raises_value_error(role):
    with pytest.raises(ValueError):
        mcp_actor("agente-1", "seat-1", role)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        rest_actor(role, "Ana", "localhost")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        ws_actor(role, "Ana", "conn-1")  # type: ignore[arg-type]


def test_invalid_transport_raises_value_error():
    with pytest.raises(ValueError):
        Actor(
            client_id="agente-1",
            seat_id="seat-1",
            role="gm",
            transport="grpc",  # type: ignore[arg-type]
            author="Ana",
            rate_key="x",
        )


@pytest.mark.parametrize("client_id", ["", "   ", " agente-1", "agente-1 "])
def test_invalid_client_id_raises_value_error(client_id):
    with pytest.raises(ValueError):
        Actor(
            client_id=client_id,
            seat_id="seat-1",
            role="gm",
            transport="rest",
            author="Ana",
            rate_key="x",
        )


@pytest.mark.parametrize("seat_id", ["", "   ", " seat-1", "seat-1 "])
def test_invalid_seat_id_raises_value_error(seat_id):
    with pytest.raises(ValueError):
        Actor(
            client_id="agente-1",
            seat_id=seat_id,
            role="gm",
            transport="rest",
            author="Ana",
            rate_key="x",
        )


@pytest.mark.parametrize("field_name", ["author", "rate_key"])
@pytest.mark.parametrize("value", ["", "   "])
def test_empty_author_or_rate_key_raises_value_error(field_name, value):
    kwargs = {
        "client_id": "agente-1",
        "seat_id": "seat-1",
        "role": "gm",
        "transport": "rest",
        "author": "Ana",
        "rate_key": "x",
    }
    kwargs[field_name] = value
    with pytest.raises(ValueError):
        Actor(**kwargs)


def test_action_error_stores_fields_and_builds_payload():
    error = ActionError(
        "invalid_formula",
        "fórmula inválida",
        status_code=422,
        position=3,
    )
    assert error.code == "invalid_formula"
    assert error.message == "fórmula inválida"
    assert error.status_code == 422
    assert error.position == 3
    assert error.to_payload() == {
        "code": "invalid_formula",
        "message": "fórmula inválida",
        "position": 3,
    }


def test_action_error_defaults():
    error = ActionError("forbidden", "sem permissão")
    assert error.status_code == 400
    assert error.position is None
    assert error.to_payload() == {
        "code": "forbidden",
        "message": "sem permissão",
        "position": None,
    }


@pytest.mark.parametrize(
    "kwargs",
    [
        {"code": "", "message": "ok"},
        {"code": "   ", "message": "ok"},
        {"code": "x", "message": ""},
        {"code": "x", "message": "  "},
        {"code": "x", "message": "ok", "status_code": 399},
        {"code": "x", "message": "ok", "status_code": 600},
    ],
)
def test_action_error_validates_inputs(kwargs):
    with pytest.raises(ValueError):
        ActionError(**kwargs)
