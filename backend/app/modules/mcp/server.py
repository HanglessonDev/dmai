"""Fábrica do servidor MCP do Caverna VTT."""

from __future__ import annotations

from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from pydantic import AnyHttpUrl

from .auth import StaticTokenVerifier
from .tools import VttTools


def build_server(
    token: str,
    tools: VttTools,
    *,
    issuer_url: str = "http://localhost:8000",
    resource_url: str = "http://localhost:8000/mcp/",
) -> MCPServer:
    server = MCPServer(
        name="caverna-vtt",
        instructions=(
            "Servidor MCP do Caverna VTT. Use dice_roll para rolar dados, "
            "initiative_list para consultar a iniciativa e initiative_next "
            "para avançar o turno."
        ),
        token_verifier=StaticTokenVerifier(token),
        auth=AuthSettings(
            issuer_url=AnyHttpUrl(issuer_url),
            resource_server_url=AnyHttpUrl(resource_url),
            required_scopes=["vtt:access"],
            validate_token_resource=False,
        ),
    )
    server.add_tool(
        tools.dice_roll,
        name="dice_roll",
        description="Rola uma fórmula de dados e devolve o resultado persistido.",
    )
    server.add_tool(
        tools.initiative_list,
        name="initiative_list",
        description="Lista as entradas da iniciativa e o turno atual.",
    )
    server.add_tool(
        tools.initiative_next,
        name="initiative_next",
        description="Avança o turno da iniciativa e devolve o novo turno.",
    )
    return server