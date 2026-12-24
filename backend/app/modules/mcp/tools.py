from typing import Literal

from mcp.server.mcpserver.exceptions import ToolError

from app.core.actors import Actor, ActionError
from app.modules.dice import DiceGateway, RollEnvelope, DiceError
from app.modules.initiative import InitiativeGateway, InitiativeState


class VttTools:
    def __init__(
        self,
        dice_gateway: DiceGateway,
        initiative_gateway: InitiativeGateway,
        initiative_state: InitiativeState,
    ) -> None:
        self._dice_gateway = dice_gateway
        self._initiative_gateway = initiative_gateway
        self._initiative_state = initiative_state

    async def dice_roll(
        self,
        actor: Actor,
        *,
        formula: str,
        visibility: Literal["public", "gm_only"] = "public",
        idempotency_key: str | None = None,
    ) -> RollEnvelope:
        try:
            return await self._dice_gateway.roll(
                actor,
                formula=formula,
                visibility=visibility,
                idempotency_key=idempotency_key,
            )
        except ActionError as exc:
            raise ToolError(f"{exc.code}: {exc.message}")
        except DiceError as exc:
            raise ToolError(f"{exc.code.value}: {exc.message}")

    async def initiative_list(self, actor: Actor) -> dict[str, object]:
        return {
            "turn": self._initiative_state.turn,
            "entries": [entry.model_dump() for entry in self._initiative_state.list()],
        }

    async def initiative_next(
        self,
        actor: Actor,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, int | None]:
        try:
            return await self._initiative_gateway.next_turn(
                actor,
                idempotency_key=idempotency_key,
            )
        except ActionError as exc:
            raise ToolError(f"{exc.code}: {exc.message}")
