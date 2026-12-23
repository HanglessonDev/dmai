import asyncio

from fastapi.testclient import TestClient
from mcp import Client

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
    server = build_server("test-token", VttTools(app.state.dice, app.state.initiative))

    async def scenario():
        async with Client(server, raise_exceptions=False) as client:
            listed = await client.list_tools()
            assert sorted(tool.name for tool in listed.tools) == ["dice_roll", "initiative_list", "initiative_next"]
            roll = await client.call_tool("dice_roll", {"formula": "2d6+1", "author": "Agente"})
            assert roll.is_error is False
            assert roll.structured_content["formula"] == "2d6+1"
            assert roll.structured_content["author"] == "Agente"
            bad = await client.call_tool("dice_roll", {"formula": "1d0"})
            assert bad.is_error is True and "invalid_formula:" in bad.content[0].text
            listed_init = await client.call_tool("initiative_list", {})
            assert listed_init.structured_content == {"turn": 0, "entries": []}
            nxt = await client.call_tool("initiative_next", {})
            assert nxt.structured_content == {"turn": None}

    asyncio.run(scenario())
