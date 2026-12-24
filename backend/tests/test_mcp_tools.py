import asyncio
import pytest
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError

from app.core.actors import mcp_actor
from app.modules.mcp.auth import RegistryTokenVerifier
from app.modules.mcp.tools import VttTools
from app.modules.mcp.server import build_server


def _tools(app):
    return VttTools(app.state.dice_gateway, app.state.initiative_gateway, app.state.initiative)


@pytest.fixture
def gm_actor():
    return mcp_actor("gm-agent", "gm", "gm")


@pytest.fixture
def player_actor():
    return mcp_actor("alaric-agent", "alaric", "player")


def test_dice_roll_returns_roll_envelope(make_dice_app, gm_actor):
    app = make_dice_app()
    tools = _tools(app)

    async def scenario():
        return await tools.dice_roll(gm_actor, formula="2d6+1", visibility="public")

    envelope = asyncio.run(scenario())
    assert envelope.formula == "2d6+1"
    assert envelope.author == "gm-agent"
    assert envelope.visibility == "public"
    assert envelope.id >= 1


def test_dice_roll_maps_dice_error_to_tool_error(make_dice_app, gm_actor):
    app = make_dice_app()
    tools = _tools(app)

    with pytest.raises(ToolError) as excinfo:
        asyncio.run(tools.dice_roll(gm_actor, formula="1d0"))
    assert str(excinfo.value) == "invalid_formula: a die needs at least 1 side, got d0"


def test_initiative_list_returns_sorted_entries(make_dice_app, player_actor):
    app = make_dice_app()
    state = app.state.initiative
    from app.modules.initiative import EntryCreate
    state.add(EntryCreate(name="Goblin", value=12))
    state.add(EntryCreate(name="Alaric", value=19))
    state.turn = 1
    tools = _tools(app)

    result = asyncio.run(tools.initiative_list(player_actor))
    assert result == {
        "turn": 1,
        "entries": [
            {"id": 2, "name": "Alaric", "value": 19},
            {"id": 1, "name": "Goblin", "value": 12},
        ],
    }


def test_initiative_next_advances_and_cycles(make_dice_app, gm_actor):
    app = make_dice_app()
    state = app.state.initiative
    from app.modules.initiative import EntryCreate
    state.add(EntryCreate(name="Alaric", value=19))
    state.add(EntryCreate(name="Goblin", value=12))
    tools = _tools(app)

    assert asyncio.run(tools.initiative_next(gm_actor)) == {"turn": 1}
    assert asyncio.run(tools.initiative_next(gm_actor)) == {"turn": 0}
    assert state.turn == 0


def test_initiative_next_without_entries_returns_none(make_dice_app, gm_actor):
    app = make_dice_app()
    tools = _tools(app)

    assert asyncio.run(tools.initiative_next(gm_actor)) == {"turn": None}


def test_dice_roll_detailed_via_in_memory_client(make_dice_app, gm_actor):
    app = make_dice_app()
    tools = _tools(app)
    server = build_server(RegistryTokenVerifier((), legacy_token="test-token"), tools)

    async def scenario():
        async with Client(server, raise_exceptions=False) as client:
            # Sem identidade via HTTP, deve falhar (fail-closed)
            roll_min = await client.call_tool("dice_roll", {"formula": "1d6"})
            assert roll_min.is_error is True
            assert "forbidden" in roll_min.content[0].text

    asyncio.run(scenario())


def test_dice_roll_input_schema_defaults(make_dice_app, gm_actor):
    app = make_dice_app()
    tools = _tools(app)
    server = build_server(RegistryTokenVerifier((), legacy_token="test-token"), tools)

    async def scenario():
        async with Client(server, raise_exceptions=False) as client:
            listed = await client.list_tools()
            dice_tool = next(t for t in listed.tools if t.name == "dice_roll")
            schema = dice_tool.input_schema
            props = schema.get("properties", {})
            assert props.get("visibility", {}).get("default") == "public"
            assert props.get("visibility", {}).get("enum") == ["public", "gm_only"]
            assert "author" not in props
            assert "seed" not in props

    asyncio.run(scenario())


def test_player_barrado_em_gm_only(make_dice_app, player_actor):
    app = make_dice_app()
    tools = _tools(app)
    with pytest.raises(ToolError) as excinfo:
        asyncio.run(tools.dice_roll(player_actor, formula="1d6", visibility="gm_only"))
    assert "forbidden" in str(excinfo.value)


def test_player_nao_avanca_iniciativa(make_dice_app, player_actor):
    app = make_dice_app()
    state = app.state.initiative
    from app.modules.initiative import EntryCreate
    state.add(EntryCreate(name="Alaric", value=19))
    tools = _tools(app)
    with pytest.raises(ToolError) as excinfo:
        asyncio.run(tools.initiative_next(player_actor))
    assert "forbidden" in str(excinfo.value)
    assert state.turn == 0


def test_dice_roll_idempotency(make_dice_app, gm_actor):
    app = make_dice_app()
    tools = _tools(app)
    key = "test-key"
    
    r1 = asyncio.run(tools.dice_roll(gm_actor, formula="1d20", idempotency_key=key))
    r2 = asyncio.run(tools.dice_roll(gm_actor, formula="1d20", idempotency_key=key))
    
    assert r1.id == r2.id
    assert r1.author == "gm-agent"
    assert r2.author == "gm-agent"


def test_initiative_next_idempotency(make_dice_app, gm_actor):
    app = make_dice_app()
    state = app.state.initiative
    from app.modules.initiative import EntryCreate
    state.add(EntryCreate(name="Alaric", value=19))
    state.add(EntryCreate(name="Goblin", value=12))
    tools = _tools(app)
    key = "test-key"
    
    r1 = asyncio.run(tools.initiative_next(gm_actor, idempotency_key=key))
    r2 = asyncio.run(tools.initiative_next(gm_actor, idempotency_key=key))
    
    assert r1 == r2
    assert state.turn == 1
