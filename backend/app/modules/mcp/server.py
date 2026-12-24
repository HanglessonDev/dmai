from typing import Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import TokenVerifier
from mcp.server.auth.settings import AuthSettings

from app.core.actors import mcp_actor, Actor
from app.modules.dice import RollEnvelope
from app.modules.mcp.tools import VttTools


def _actor_from_access_token() -> Actor:
    token = get_access_token()
    if token is None:
        raise ToolError("forbidden: identidade MCP ausente")
    
    client_id = token.client_id.strip()
    if not client_id:
        raise ToolError("forbidden: identidade MCP inválida")
    
    # Scopes check: role:<valor> and seat:<valor>
    roles = [s.split(":", 1)[1] for s in token.scopes if s.startswith("role:")]
    seats = [s.split(":", 1)[1] for s in token.scopes if s.startswith("seat:")]
    
    if len(roles) != 1 or len(seats) != 1 or "vtt:access" not in token.scopes:
        raise ToolError("forbidden: identidade MCP inválida")
        
    role = roles[0]
    seat_id = seats[0]
    
    if not seat_id:
        raise ToolError("forbidden: identidade MCP inválida")

    # Claims check: role/seat_id must match scopes
    if token.claims.get("role") and token.claims.get("role") != role:
        raise ToolError("forbidden: identidade MCP inválida")
    if token.claims.get("seat_id") and token.claims.get("seat_id") != seat_id:
        raise ToolError("forbidden: identidade MCP inválida")

    return mcp_actor(client_id, seat_id, role)


def build_server(
    verifier: TokenVerifier,
    tools: VttTools,
    *,
    issuer_url: str = "http://localhost:8000",
    resource_url: str = "http://localhost:8000/mcp/",
) -> MCPServer:
    server = MCPServer(
        "caverna-vtt",
        "0.1.0",
        auth=AuthSettings(
            required_scopes=["vtt:access"],
            validate_token_resource=False,
            issuer_url=issuer_url,
            resource_server_url=resource_url,
        ),
        token_verifier=verifier,
    )

    @server.tool(
        "dice_roll",
        description="Rola dados",
    )
    async def dice_roll(
        formula: str,
        visibility: Literal["public", "gm_only"] = "public",
        idempotency_key: str | None = None,
    ) -> RollEnvelope:
        return await tools.dice_roll(
            _actor_from_access_token(),
            formula=formula,
            visibility=visibility,
            idempotency_key=idempotency_key,
        )

    @server.tool("initiative_list", description="Lista iniciativa")
    async def initiative_list() -> dict[str, object]:
        return await tools.initiative_list(_actor_from_access_token())

    @server.tool(
        "initiative_next",
        description="Avança turno",
    )
    async def initiative_next(
        idempotency_key: str | None = None,
    ) -> dict[str, int | None]:
        return await tools.initiative_next(
            _actor_from_access_token(),
            idempotency_key=idempotency_key,
        )

    return server
