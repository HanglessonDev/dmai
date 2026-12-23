import asyncio

import pytest
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError

from app.modules.initiative import EntryCreate
from app.modules.mcp.server import build_server
from app.modules.mcp.tools import VttTools


def test_dice_roll_returns_roll_envelope(make_dice_app):
    app = make_dice_app()
    tools = VttTools(app.state.dice, app.state.initiative)

    async def scenario():
        return await tools.dice_roll("2d6+1", author="Agente", visibility="public")

    envelope = asyncio.run(scenario())
    assert envelope.formula == "2d6+1"
    assert envelope.author == "Agente"
    assert envelope.visibility == "public"
    assert envelope.id >= 1


def test_dice_roll_maps_dice_error_to_tool_error(make_dice_app):
    app = make_dice_app()
    tools = VttTools(app.state.dice, app.state.initiative)

    with pytest.raises(ToolError) as excinfo:
        asyncio.run(tools.dice_roll("1d0", author="Agente"))
    assert str(excinfo.value) == "invalid_formula: a die needs at least 1 side, got d0"


def test_initiative_list_returns_sorted_entries(make_dice_app):
    app = make_dice_app()
    state = app.state.initiative
    state.add(EntryCreate(name="Goblin", value=12))
    state.add(EntryCreate(name="Alaric", value=19))
    state.turn = 1
    tools = VttTools(app.state.dice, state)

    result = asyncio.run(tools.initiative_list())
    assert result == {
        "turn": 1,
        "entries": [
            {"id": 2, "name": "Alaric", "value": 19},
            {"id": 1, "name": "Goblin", "value": 12},
        ],
    }


def test_initiative_next_advances_and_cycles(make_dice_app):
    app = make_dice_app()
    state = app.state.initiative
    state.add(EntryCreate(name="Alaric", value=19))
    state.add(EntryCreate(name="Goblin", value=12))
    tools = VttTools(app.state.dice, state)

    assert asyncio.run(tools.initiative_next()) == {"turn": 1}
    assert asyncio.run(tools.initiative_next()) == {"turn": 0}
    assert state.turn == 0


def test_initiative_next_without_entries_returns_none(make_dice_app):
    app = make_dice_app()
    tools = VttTools(app.state.dice, app.state.initiative)

    assert asyncio.run(tools.initiative_next()) == {"turn": None}


def test_dice_roll_detailed_via_in_memory_client(make_dice_app):
    """Teste detalhado de dice_roll via Client em memória (ignora auth HTTP)."""
    app = make_dice_app()
    tools = VttTools(app.state.dice, app.state.initiative)
    server = build_server("test-token", tools)

    async def scenario():
        async with Client(server, raise_exceptions=False) as client:
            # (a) chamada mínima: só formula
            roll_min = await client.call_tool("dice_roll", {"formula": "1d6"})
            assert roll_min.is_error is False
            sc = roll_min.structured_content
            assert sc["author"] == "MCP"
            assert sc["visibility"] == "public"
            assert sc["seed"] and isinstance(sc["seed"], str) and len(sc["seed"]) > 0

            # (b) visibility="gm_only"
            roll_gm = await client.call_tool("dice_roll", {"formula": "1d6", "visibility": "gm_only"})
            assert roll_gm.is_error is False
            assert roll_gm.structured_content["visibility"] == "gm_only"

            # (c) visibility inválida é barrada no schema (Literal), antes
            # de executar a tool.
            roll_bad_vis = await client.call_tool("dice_roll", {"formula": "1d6", "visibility": "invalida"})
            assert roll_bad_vis.is_error is True

    asyncio.run(scenario())


def test_dice_roll_input_schema_defaults(make_dice_app):
    """Confere defaults no inputSchema de dice_roll em list_tools."""
    app = make_dice_app()
    tools = VttTools(app.state.dice, app.state.initiative)
    server = build_server("test-token", tools)

    async def scenario():
        async with Client(server, raise_exceptions=False) as client:
            listed = await client.list_tools()
            dice_tool = next(t for t in listed.tools if t.name == "dice_roll")
            schema = dice_tool.input_schema
            props = schema.get("properties", {})
            # author default "MCP"
            assert props.get("author", {}).get("default") == "MCP"
            # visibility default "public" e enumerada no schema
            assert props.get("visibility", {}).get("default") == "public"
            assert props.get("visibility", {}).get("enum") == ["public", "gm_only"]
            # seed NÃO é exposto ao cliente MCP (spec 0001: só teste/replay)
            assert "seed" not in props
            required = schema.get("required", [])
            assert "formula" in required
            assert "author" not in required
            assert "visibility" not in required
            assert "seed" not in required

    asyncio.run(scenario())
