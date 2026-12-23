"""Testes do verificador MCP por registro de clientes (spec 0003, S03)."""

import asyncio
import hashlib
import hmac

import pytest

from app.config import McpClientConfig
from app.modules.mcp.auth import RegistryTokenVerifier, StaticTokenVerifier


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _client(
    client_id: str = "agente-gm",
    seat_id: str = "mesa-1",
    role: str = "gm",
    token: str = "a" * 32,
) -> McpClientConfig:
    return McpClientConfig(
        client_id=client_id,
        seat_id=seat_id,
        role=role,  # type: ignore[arg-type]
        token_sha256=_hash(token),
    )


def test_client_gm_returns_correct_scopes():
    async def scenario():
        client = _client()
        verifier = RegistryTokenVerifier([client])
        token = "a" * 32
        result = await verifier.verify_token(token)
        assert result is not None
        assert result.client_id == "agente-gm"
        assert result.claims == {"role": "gm", "seat_id": "mesa-1"}
        assert result.scopes == ["vtt:access", "role:gm", "seat:mesa-1"]
        assert result.token == ""

    asyncio.run(scenario())


def test_client_player_returns_correct_scopes():
    async def scenario():
        client = _client(
            client_id="agente-player",
            seat_id="alaric",
            role="player",
            token="b" * 32,
        )
        verifier = RegistryTokenVerifier([client])
        token = "b" * 32
        result = await verifier.verify_token(token)
        assert result is not None
        assert result.client_id == "agente-player"
        assert result.claims == {"role": "player", "seat_id": "alaric"}
        assert result.scopes == ["vtt:access", "role:player", "seat:alaric"]
        assert result.token == ""

    asyncio.run(scenario())


def test_empty_token_returns_none():
    async def scenario():
        verifier = RegistryTokenVerifier([_client()])
        assert await verifier.verify_token("") is None

    asyncio.run(scenario())


def test_wrong_token_returns_none():
    async def scenario():
        client = _client(token="a" * 32)
        verifier = RegistryTokenVerifier([client])
        assert await verifier.verify_token("wrong" + "a" * 27) is None

    asyncio.run(scenario())


def test_short_token_returns_none_even_if_hash_matches():
    """Token com menos de 32 chars deve falhar mesmo que o hash coincida."""
    async def scenario():
        token = "short"
        client = McpClientConfig(
            client_id="agente-gm",
            seat_id="mesa-1",
            role="gm",
            token_sha256=_hash(token),
        )
        verifier = RegistryTokenVerifier([client])
        assert await verifier.verify_token(token) is None

    asyncio.run(scenario())


def test_empty_registry_no_legacy_returns_none():
    async def scenario():
        verifier = RegistryTokenVerifier([])
        assert await verifier.verify_token("qualquer-coisa") is None

    asyncio.run(scenario())


def test_legacy_correct_token_returns_mcp_agent():
    async def scenario():
        verifier = RegistryTokenVerifier([], legacy_token="segredo-legado")
        result = await verifier.verify_token("segredo-legado")
        assert result is not None
        assert result.client_id == "mcp-agent"
        assert result.claims == {"role": "gm", "seat_id": "gm"}
        assert result.scopes == ["vtt:access", "role:gm", "seat:gm"]
        assert result.token == ""

    asyncio.run(scenario())


def test_legacy_wrong_token_returns_none():
    async def scenario():
        verifier = RegistryTokenVerifier([], legacy_token="segredo-legado")
        assert await verifier.verify_token("errado") is None

    asyncio.run(scenario())


def test_legacy_empty_rejects_any_token():
    async def scenario():
        verifier = RegistryTokenVerifier([], legacy_token="")
        assert await verifier.verify_token("qualquer") is None

    asyncio.run(scenario())


def test_rotation_two_hashes_same_client_both_pass():
    """Dois hashes do mesmo cliente/assento/papel: ambos os tokens passam."""
    async def scenario():
        token_old = "a" * 32
        token_new = "b" * 32
        client1 = _client(token=token_old)
        client2 = _client(token=token_new)
        verifier = RegistryTokenVerifier([client1, client2])

        r1 = await verifier.verify_token(token_old)
        r2 = await verifier.verify_token(token_new)
        assert r1 is not None and r1.client_id == "agente-gm"
        assert r2 is not None and r2.client_id == "agente-gm"

    asyncio.run(scenario())


def test_revocation_new_verifier_rejects_old_token():
    """Verificador só com hash novo rejeita token antigo (revogação simulada)."""
    async def scenario():
        token_old = "a" * 32
        token_new = "b" * 32
        client_new = _client(token=token_new)
        verifier = RegistryTokenVerifier([client_new])
        assert await verifier.verify_token(token_old) is None
        assert await verifier.verify_token(token_new) is not None

    asyncio.run(scenario())


def test_clients_and_legacy_together_raise_value_error():
    async def scenario():
        with pytest.raises(ValueError):
            RegistryTokenVerifier([_client()], legacy_token="segredo")

    asyncio.run(scenario())


def test_static_token_verifier_still_works_and_includes_gm_scope():
    async def scenario():
        verifier = StaticTokenVerifier("segredo-legado")
        result = await verifier.verify_token("segredo-legado")
        assert result is not None
        assert result.client_id == "mcp-agent"
        assert "gm" in result.scopes
        assert result.scopes == ["vtt:access", "role:gm", "seat:gm", "gm"]
        assert result.claims == {"role": "gm", "seat_id": "gm"}

    asyncio.run(scenario())


def test_static_token_verifier_wrong_token_returns_none():
    async def scenario():
        verifier = StaticTokenVerifier("segredo-legado")
        assert await verifier.verify_token("errado") is None

    asyncio.run(scenario())


def test_static_token_verifier_empty_token_returns_none():
    async def scenario():
        verifier = StaticTokenVerifier("")
        assert await verifier.verify_token("qualquer") is None

    asyncio.run(scenario())
