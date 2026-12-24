import asyncio
import hashlib
import json

from fastapi.testclient import TestClient
from mcp import Client
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.middleware.auth_context import auth_context_var

from app.modules.mcp.auth import RegistryTokenVerifier
from app.modules.mcp.server import build_server
from app.modules.mcp.tools import VttTools

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "0.1"},
    },
}
HEADERS = {"Accept": "application/json, text/event-stream"}

GM_TOKEN = "gm-token-de-teste-" + "g" * 40
PLAYER_TOKEN = "player-token-de-teste-" + "p" * 40

def _mcp_client(client_id, seat_id, role, token):
    return {
        "client_id": client_id,
        "seat_id": seat_id,
        "role": role,
        "token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
    }

def _structured_content(result):
    structured = result.get("structuredContent")
    if structured is not None:
        return structured
    return json.loads(result["content"][0]["text"])

def _call_tool_http(client, token, name, arguments):
    auth_headers = {"Authorization": f"Bearer {token}", **HEADERS}
    init_resp = client.post("/mcp/", json=INITIALIZE, headers=auth_headers)
    assert init_resp.status_code == 200
    session_id = init_resp.headers.get("Mcp-Session-Id")
    assert session_id, "initialize deve devolver header Mcp-Session-Id"

    headers = {**auth_headers, "Mcp-Session-Id": session_id}
    notif_resp = client.post(
        "/mcp/",
        json={"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        headers=headers,
    )
    assert notif_resp.status_code in (200, 202)

    call_resp = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        },
        headers=headers,
    )
    assert call_resp.status_code == 200
    data = call_resp.json()
    assert "result" in data, data
    return data["result"]


def test_mcp_endpoint_requires_bearer_token(make_dice_app):
    app = make_dice_app(mcp_token="test-token")
    with TestClient(app, base_url="http://localhost:8000") as client:
        assert client.post("/mcp/", json=INITIALIZE, headers=HEADERS).status_code == 401
        wrong = {"Authorization": "Bearer errado", **HEADERS}
        assert client.post("/mcp/", json=INITIALIZE, headers=wrong).status_code == 401
        ok = {"Authorization": "Bearer test-token", **HEADERS}
        response = client.post("/mcp/", json=INITIALIZE, headers=ok)
        assert response.status_code == 200
        assert response.json()["result"]["serverInfo"]["name"] == "caverna-vtt"


def test_mcp_server_lists_and_calls_tools(make_dice_app):
    app = make_dice_app(mcp_token="test-token")
    server = build_server(RegistryTokenVerifier((), legacy_token="test-token"), VttTools(app.state.dice_gateway, app.state.initiative_gateway, app.state.initiative))

    async def scenario():
        # Simula token válido
        class DummyAuthUser:
            def __init__(self, token):
                self.access_token = token
        token = AccessToken(
            token="test-token",
            client_id="gm-agent",
            scopes=["vtt:access", "role:gm", "seat:gm"],
            claims={"role": "gm", "seat_id": "gm"},
        )
        token_ctx = auth_context_var.set(DummyAuthUser(token))
        try:
            async with Client(server, raise_exceptions=False) as client:
                listed = await client.list_tools()
                assert sorted(tool.name for tool in listed.tools) == ["dice_roll", "initiative_list", "initiative_next"]
                roll = await client.call_tool("dice_roll", {"formula": "2d6+1"})
                assert roll.is_error is False
                assert roll.structured_content["formula"] == "2d6+1"
                bad = await client.call_tool("dice_roll", {"formula": "1d0"})
                assert bad.is_error is True and "invalid_formula:" in bad.content[0].text
                listed_init = await client.call_tool("initiative_list", {})
                assert listed_init.structured_content == {"turn": 0, "entries": []}
                nxt = await client.call_tool("initiative_next", {})
                assert nxt.structured_content == {"turn": None}
        finally:
            auth_context_var.reset(token_ctx)

    asyncio.run(scenario())


def test_mcp_fail_closed_when_token_empty(make_dice_app):
    """App com mcp_token vazio rejeita qualquer Bearer (fail-closed)."""
    app = make_dice_app(mcp_token="")
    with TestClient(app, base_url="http://localhost:8000") as client:
        assert client.post("/mcp/", json=INITIALIZE, headers=HEADERS).status_code == 401
        wrong = {"Authorization": "Bearer qualquer", **HEADERS}
        assert client.post("/mcp/", json=INITIALIZE, headers=wrong).status_code == 401


def test_mcp_full_http_flow_with_session(make_dice_app):
    """Fluxo MCP real via HTTP autenticado: initialize -> captura session-id -> tools/list -> tools/call."""
    app = make_dice_app(mcp_token="test-token")
    with TestClient(app, base_url="http://localhost:8000") as client:
        auth_headers = {"Authorization": "Bearer test-token", **HEADERS}

        # 1. initialize + capturar Mcp-Session-Id
        init_resp = client.post("/mcp/", json=INITIALIZE, headers=auth_headers)
        assert init_resp.status_code == 200
        session_id = init_resp.headers.get("Mcp-Session-Id")
        assert session_id, "initialize deve devolver header Mcp-Session-Id"

        # 2. notifications/initialized (obrigatório pelo protocolo)
        notif = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
            "params": {},
        }
        notif_headers = {**auth_headers, "Mcp-Session-Id": session_id}
        notif_resp = client.post("/mcp/", json=notif, headers=notif_headers)
        assert notif_resp.status_code in (200, 202)

        # 3. tools/list
        list_req = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
        list_resp = client.post("/mcp/", json=list_req, headers=notif_headers)
        assert list_resp.status_code == 200
        list_data = list_resp.json()
        tool_names = sorted(t["name"] for t in list_data["result"]["tools"])
        assert tool_names == ["dice_roll", "initiative_list", "initiative_next"]

        # 4. tools/call dice_roll
        call_req = {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "dice_roll", "arguments": {"formula": "2d6+1"}},
        }
        call_resp = client.post("/mcp/", json=call_req, headers=notif_headers)
        assert call_resp.status_code == 200
        call_data = call_resp.json()
        assert call_data["result"]["isError"] is False
        # structuredContent pode vir direto no result ou dentro de content[0].text
        sc = call_data["result"].get("structuredContent")
        if sc is None:
            sc = json.loads(call_data["result"]["content"][0]["text"])
        assert sc["formula"] == "2d6+1"
        assert sc["author"] == "mcp-agent"

        # 5. tools/call initiative_list
        call_init = {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "initiative_list", "arguments": {}},
        }
        init_resp2 = client.post("/mcp/", json=call_init, headers=notif_headers)
        assert init_resp2.status_code == 200
        init_data = init_resp2.json()
        assert init_data["result"]["isError"] is False


def test_mcp_disabled_module_returns_404_and_trailing_slash(make_dice_app):
    """Sem módulo mcp habilitado, /mcp/ deve 404; lifespan não quebra. Com mcp, /mcp sem barra redireciona 307 para /mcp/."""
    # App SEM mcp
    app_no_mcp = make_dice_app(enabled_modules=["initiative"])
    with TestClient(app_no_mcp, base_url="http://localhost:8000") as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["modules"] == ["initiative"]
        assert client.post("/mcp/", json=INITIALIZE, headers=HEADERS).status_code == 404
        assert client.get("/mcp/", headers=HEADERS).status_code == 404

    # App COM mcp - /mcp sem barra final deve redirecionar 307 para /mcp/
    app_with_mcp = make_dice_app(mcp_token="test-token", enabled_modules=["initiative", "dice", "mcp"])
    with TestClient(app_with_mcp, base_url="http://localhost:8000") as client:
        auth_headers = {"Authorization": "Bearer test-token", **HEADERS}
        resp_no_slash = client.post("/mcp", json=INITIALIZE, headers=auth_headers, follow_redirects=False)
        assert resp_no_slash.status_code == 307
        assert resp_no_slash.headers["location"] == "http://localhost:8000/mcp/"


def test_mcp_remote_host_is_rejected_by_sdk_allowlist(make_dice_app):
    """Host fora de localhost recebe 421 mesmo com Bearer válido."""
    app = make_dice_app(mcp_token="test-token")
    with TestClient(app, base_url="http://mesa.example.com") as client:
        headers = {"Authorization": "Bearer test-token", **HEADERS}
        response = client.post("/mcp/", json=INITIALIZE, headers=headers)
        assert response.status_code == 421


def test_mcp_registry_gm_token_calls_gm_only_tool(make_dice_app):
    app = make_dice_app(
        mcp_token="",
        mcp_tokens=[_mcp_client("gm-agent", "gm", "gm", GM_TOKEN)],
    )
    with TestClient(app, base_url="http://localhost:8000") as client:
        result = _call_tool_http(
            client,
            GM_TOKEN,
            "dice_roll",
            {"formula": "1d6", "visibility": "gm_only"},
        )

    assert result["isError"] is False
    assert _structured_content(result)["author"] == "gm-agent"


def test_mcp_registry_player_token_is_restricted(make_dice_app):
    app = make_dice_app(
        mcp_token="",
        mcp_tokens=[_mcp_client("alaric-agent", "alaric", "player", PLAYER_TOKEN)],
    )
    with TestClient(app, base_url="http://localhost:8000") as client:
        public = _call_tool_http(
            client,
            PLAYER_TOKEN,
            "dice_roll",
            {"formula": "1d6", "visibility": "public"},
        )
        gm_only = _call_tool_http(
            client,
            PLAYER_TOKEN,
            "dice_roll",
            {"formula": "1d6", "visibility": "gm_only"},
        )
        next_turn = _call_tool_http(client, PLAYER_TOKEN, "initiative_next", {})

    assert public["isError"] is False
    assert _structured_content(public)["author"] == "alaric-agent"
    assert gm_only["isError"] is True
    assert "forbidden" in gm_only["content"][0]["text"]
    assert next_turn["isError"] is True
    assert "forbidden" in next_turn["content"][0]["text"]


def test_mcp_player_public_roll_broadcasts_and_gm_only_does_not(make_dice_app):
    app = make_dice_app(
        mcp_token="",
        mcp_tokens=[_mcp_client("alaric-agent", "alaric", "player", PLAYER_TOKEN)],
    )
    with TestClient(app, base_url="http://localhost:8000") as client:
        with client.websocket_connect("/ws") as ws:
            assert ws.receive_json()["type"] == "welcome"

            forbidden = _call_tool_http(
                client,
                PLAYER_TOKEN,
                "dice_roll",
                {"formula": "1d6", "visibility": "gm_only"},
            )
            assert forbidden["isError"] is True
            assert "forbidden" in forbidden["content"][0]["text"]

            public = _call_tool_http(
                client,
                PLAYER_TOKEN,
                "dice_roll",
                {"formula": "1d6", "visibility": "public"},
            )
            assert public["isError"] is False
            roll = _structured_content(public)
            assert roll["author"] == "alaric-agent"

            message = ws.receive_json()

    assert message["type"] == "dice.result"
    assert message["author"] == "alaric-agent"
    assert message["visibility"] == "public"
    assert message["roll"]["id"] == roll["id"]
    assert message["roll"]["author"] == "alaric-agent"
    assert message["roll"]["formula"] == "1d6"


def test_mcp_rate_limit_blocks_extra_roll(make_dice_app):
    app = make_dice_app(
        mcp_token="",
        mcp_tokens=[_mcp_client("alaric-agent", "alaric", "player", PLAYER_TOKEN)],
        dice_rate_limit="1/60s",
    )
    with TestClient(app, base_url="http://localhost:8000") as client:
        first = _call_tool_http(
            client,
            PLAYER_TOKEN,
            "dice_roll",
            {"formula": "1d6", "visibility": "public"},
        )
        second = _call_tool_http(
            client,
            PLAYER_TOKEN,
            "dice_roll",
            {"formula": "1d6", "visibility": "public"},
        )

    assert first["isError"] is False
    assert _structured_content(first)["author"] == "alaric-agent"
    assert second["isError"] is True
    assert "rate_limited" in second["content"][0]["text"]

    entries = [
        entry
        for entry in app.state.audit_log.recent(10)
        if entry.client_id == "alaric-agent" and entry.action == "dice_roll"
    ]
    assert len(entries) == 2
    assert [entry.status for entry in entries].count("ok") == 1
    assert any(
        entry.status == "error" and entry.error_code == "rate_limited"
        for entry in entries
    )
