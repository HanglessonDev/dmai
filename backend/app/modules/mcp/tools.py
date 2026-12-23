"""Ferramentas MCP expostas pelo Caverna VTT."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver.exceptions import ToolError

from app.modules.dice.models import DiceError, RollEnvelope


class VttTools:
    def __init__(self, dice: Any, initiative: Any) -> None:
        self._dice = dice
        self._initiative = initiative

    async def dice_roll(
        self,
        formula: str,
        author: str = "MCP",
        visibility: str = "public",
        seed: str | None = None,
    ) -> RollEnvelope:
        try:
            return await self._dice.roll(
                formula,
                author=author,
                visibility=visibility,
                seed=seed,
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