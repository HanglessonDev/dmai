"""Módulo MCP: expõe tools do Caverna VTT via Streamable HTTP."""

from __future__ import annotations

from fastapi import FastAPI

from app.core.registry import Module

from .server import build_server
from .tools import VttTools


def register(app: FastAPI) -> None:
    settings = app.state.settings
    tools = VttTools(
        app.state.dice_gateway,
        app.state.initiative_gateway,
        app.state.initiative,
    )
    server = build_server(
        settings.mcp_token,
        tools,
        issuer_url=settings.mcp_issuer_url,
        resource_url=settings.mcp_resource_url,
    )
    app.mount(
        "/mcp",
        server.streamable_http_app(streamable_http_path="/", json_response=True),
    )
    app.state.mcp = server
    app.state.mcp_session_manager = server.session_manager


module = Module(
    name="mcp",
    version="0.1.0",
    depends_on=("dice", "initiative"),
    provides=("mcp",),
    register=register,
)