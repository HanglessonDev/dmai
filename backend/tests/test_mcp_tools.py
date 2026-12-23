import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from app.modules.initiative import EntryCreate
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
