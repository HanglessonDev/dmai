import asyncio

from app.modules.mcp.auth import StaticTokenVerifier


def test_valid_token_returns_gm_access_token():
    access = asyncio.run(StaticTokenVerifier("segredo").verify_token("segredo"))
    assert access is not None
    assert access.token == "segredo"
    assert access.client_id == "mcp-agent"
    assert access.scopes == ["gm"]


def test_wrong_token_is_rejected():
    verifier = StaticTokenVerifier("segredo")
    assert asyncio.run(verifier.verify_token("errado")) is None
    assert asyncio.run(verifier.verify_token("sénha")) is None


def test_empty_configured_token_rejects_every_token():
    verifier = StaticTokenVerifier("")
    assert asyncio.run(verifier.verify_token("")) is None
    assert asyncio.run(verifier.verify_token("qualquer")) is None