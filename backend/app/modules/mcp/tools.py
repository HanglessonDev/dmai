"""Ferramentas MCP expostas pelo Caverna VTT."""

from __future__ import annotations
from typing import Literal
from mcp.server.mcpserver.exceptions import ToolError
from app.modules.dice import DiceError, DiceService, RollEnvelope
from app.modules.initiative import InitiativeState

class VttTools:
    def __init__(self, dice: DiceService, initiative: InitiativeState) -> None:
        self._dice = dice
        self._initiative = initiative

    async def dice_roll(
        self,
        formula: str,
        author: str = "MCP",
        visibility: Literal["public", "gm_only"] = "public",
    ) -> RollEnvelope:
        # Seed nunca vem do cliente MCP: seed é só teste/replay interno
        # do DiceService (spec 0001). Quem chama não pré-computa rolagem.
        try:
            return await self._dice.roll(
                formula,
                author=author,
                visibility=visibility,
            )
        except DiceError as exc:
            raise ToolError(f"{exc.code.value}: {exc.message}") from exc

    async def initiative_list(self) -> dict[str, object]:
        return {
            "turn": self._initiative.turn,
            "entries": [entry.model_dump() for entry in self._initiative.list()],
        }

    async def initiative_next(self) -> dict[str, int | None]:
        return {"turn": self._initiative.next_turn()}
