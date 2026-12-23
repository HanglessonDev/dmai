"""Testes para configuração do servidor (ADR 0002)."""

import json

import pytest
from pydantic import ValidationError

from app.config import McpClientConfig, Settings

HASH_A = "a" * 64
HASH_B = "b" * 64


def _settings(**overrides):
    return Settings(_env_file=None, **overrides)


def _clear_mcp_env(monkeypatch):
    monkeypatch.delenv("VTT_MCP_TOKEN", raising=False)
    monkeypatch.delenv("VTT_MCP_TOKENS", raising=False)


def test_enabled_modules_from_env_comma_separated(monkeypatch):
    """VTT_ENABLED_MODULES='initiative,dice,mcp' deve parsear como tupla."""
    monkeypatch.setenv("VTT_ENABLED_MODULES", "initiative,dice,mcp")
    s = Settings()
    assert s.enabled_modules == ("initiative", "dice", "mcp")


def test_enabled_modules_from_env_json_array(monkeypatch):
    """VTT_ENABLED_MODULES='["initiative","dice"]' (JSON) deve parsear como tupla."""
    monkeypatch.setenv("VTT_ENABLED_MODULES", '["initiative","dice"]')
    s = Settings()
    assert s.enabled_modules == ("initiative", "dice")


def test_enabled_modules_from_constructor_list():
    """Passar lista/tupla direto no construtor deve funcionar."""
    s = Settings(enabled_modules=["initiative", "dice"])
    assert s.enabled_modules == ("initiative", "dice")


def test_enabled_modules_from_constructor_tuple():
    """Passar tupla direto no construtor deve funcionar."""
    s = Settings(enabled_modules=("initiative", "dice", "mcp"))
    assert s.enabled_modules == ("initiative", "dice", "mcp")


def test_enabled_modules_default(monkeypatch):
    """Default deve ser ('initiative', 'dice', 'mcp')."""
    monkeypatch.delenv("VTT_ENABLED_MODULES", raising=False)
    s = _settings()
    assert s.enabled_modules == ("initiative", "dice", "mcp")


def test_enabled_modules_env_with_spaces(monkeypatch):
    """VTT_ENABLED_MODULES='initiative, dice , mcp' deve trimar espaços."""
    monkeypatch.setenv("VTT_ENABLED_MODULES", "initiative, dice , mcp")
    s = Settings()
    assert s.enabled_modules == ("initiative", "dice", "mcp")


def test_enabled_modules_env_json_with_spaces(monkeypatch):
    """VTT_ENABLED_MODULES='[ \"initiative\" , \"dice\" ]' deve trimar espaços."""
    monkeypatch.setenv("VTT_ENABLED_MODULES", '[ "initiative" , "dice" ]')
    s = Settings()
    assert s.enabled_modules == ("initiative", "dice")


def test_mcp_issuer_url_default(monkeypatch):
    """Default do mcp_issuer_url deve ser http://localhost:8000."""
    monkeypatch.delenv("VTT_MCP_ISSUER_URL", raising=False)
    s = _settings()
    assert s.mcp_issuer_url == "http://localhost:8000"


def test_mcp_issuer_url_from_env(monkeypatch):
    """VTT_MCP_ISSUER_URL deve sobrescrever o default."""
    monkeypatch.setenv("VTT_MCP_ISSUER_URL", "https://vtt.exemplo.com")
    s = Settings()
    assert s.mcp_issuer_url == "https://vtt.exemplo.com"


def test_mcp_resource_url_default(monkeypatch):
    """Default do mcp_resource_url deve ser http://localhost:8000/mcp/."""
    monkeypatch.delenv("VTT_MCP_RESOURCE_URL", raising=False)
    s = _settings()
    assert s.mcp_resource_url == "http://localhost:8000/mcp/"

def test_mcp_token_default_is_empty(monkeypatch):
    monkeypatch.delenv("VTT_MCP_TOKEN", raising=False)
    assert _settings().mcp_token == ""

def test_mcp_token_from_env(monkeypatch):
    monkeypatch.setenv("VTT_MCP_TOKEN", "segredo-mcp")
    assert _settings().mcp_token == "segredo-mcp"


def test_mcp_resource_url_from_env(monkeypatch):
    """VTT_MCP_RESOURCE_URL deve sobrescrever o default."""
    monkeypatch.setenv("VTT_MCP_RESOURCE_URL", "https://vtt.exemplo.com/mcp/")
    s = Settings()
    assert s.mcp_resource_url == "https://vtt.exemplo.com/mcp/"


def _client(client_id="agente-gm", seat_id="mesa-1", role="gm", token_sha256=HASH_A):
    return {
        "client_id": client_id,
        "seat_id": seat_id,
        "role": role,
        "token_sha256": token_sha256,
    }


def test_mcp_tokens_default_is_empty(monkeypatch):
    _clear_mcp_env(monkeypatch)
    assert _settings().mcp_tokens == ()


def test_mcp_tokens_accepts_list_of_dicts(monkeypatch):
    _clear_mcp_env(monkeypatch)
    s = _settings(mcp_tokens=[_client()])
    assert s.mcp_tokens == (
        McpClientConfig(
            client_id="agente-gm",
            seat_id="mesa-1",
            role="gm",
            token_sha256=HASH_A,
        ),
    )


def test_mcp_tokens_from_env_json(monkeypatch):
    _clear_mcp_env(monkeypatch)
    payload = [
        _client(client_id="agente-gm", seat_id="mesa-1", role="gm", token_sha256=HASH_A),
        _client(
            client_id="agente-player",
            seat_id="mesa-2",
            role="player",
            token_sha256=HASH_B,
        ),
    ]
    monkeypatch.setenv("VTT_MCP_TOKENS", json.dumps(payload))
    s = _settings()
    assert [(c.client_id, c.seat_id, c.role, c.token_sha256) for c in s.mcp_tokens] == [
        ("agente-gm", "mesa-1", "gm", HASH_A),
        ("agente-player", "mesa-2", "player", HASH_B),
    ]


def test_legacy_mcp_token_alone_is_valid(monkeypatch):
    _clear_mcp_env(monkeypatch)
    s = _settings(mcp_token="segredo-legado")
    assert s.mcp_token == "segredo-legado"
    assert s.mcp_tokens == ()


def test_mcp_tokens_alone_is_valid(monkeypatch):
    _clear_mcp_env(monkeypatch)
    s = _settings(mcp_tokens=[_client()])
    assert s.mcp_token == ""
    assert len(s.mcp_tokens) == 1


def test_legacy_and_mcp_tokens_together_raise(monkeypatch):
    _clear_mcp_env(monkeypatch)
    with pytest.raises(ValidationError):
        _settings(mcp_token="segredo-legado", mcp_tokens=[_client()])


def test_mcp_tokens_rotation_same_client_seat_role_is_valid(monkeypatch):
    _clear_mcp_env(monkeypatch)
    s = _settings(
        mcp_tokens=[
            _client(token_sha256=HASH_A),
            _client(token_sha256=HASH_B),
        ]
    )
    assert [c.token_sha256 for c in s.mcp_tokens] == [HASH_A, HASH_B]


def test_mcp_tokens_duplicate_hash_raises(monkeypatch):
    _clear_mcp_env(monkeypatch)
    with pytest.raises(ValidationError):
        _settings(
            mcp_tokens=[
                _client(client_id="agente-gm", seat_id="mesa-1", token_sha256=HASH_A),
                _client(client_id="agente-2", seat_id="mesa-2", token_sha256=HASH_A),
            ]
        )


def test_mcp_tokens_same_client_different_role_raises(monkeypatch):
    _clear_mcp_env(monkeypatch)
    with pytest.raises(ValidationError):
        _settings(
            mcp_tokens=[
                _client(role="gm", token_sha256=HASH_A),
                _client(role="player", token_sha256=HASH_B),
            ]
        )


def test_mcp_tokens_same_client_different_seat_raises(monkeypatch):
    _clear_mcp_env(monkeypatch)
    with pytest.raises(ValidationError):
        _settings(
            mcp_tokens=[
                _client(seat_id="mesa-1", token_sha256=HASH_A),
                _client(seat_id="mesa-2", token_sha256=HASH_B),
            ]
        )


def test_mcp_tokens_same_seat_different_client_raises(monkeypatch):
    _clear_mcp_env(monkeypatch)
    with pytest.raises(ValidationError):
        _settings(
            mcp_tokens=[
                _client(client_id="agente-gm", seat_id="mesa-1", token_sha256=HASH_A),
                _client(client_id="agente-2", seat_id="mesa-1", token_sha256=HASH_B),
            ]
        )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("client_id", ""),
        ("client_id", "Agente"),
        ("client_id", " agente"),
        ("seat_id", ""),
        ("seat_id", "Mesa"),
        ("seat_id", "mesa 1"),
        ("role", "admin"),
        ("token_sha256", "a" * 63),
        ("token_sha256", "A" * 64),
    ],
)
def test_mcp_tokens_rejects_invalid_fields(monkeypatch, field, value):
    _clear_mcp_env(monkeypatch)
    payload = _client()
    payload[field] = value
    with pytest.raises(ValidationError):
        _settings(mcp_tokens=[payload])


def test_mcp_tokens_rejects_extra_field(monkeypatch):
    _clear_mcp_env(monkeypatch)
    payload = _client()
    payload["token"] = "nao-pode"
    with pytest.raises(ValidationError):
        _settings(mcp_tokens=[payload])
