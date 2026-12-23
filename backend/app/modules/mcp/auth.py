"""Verificador de token estático do servidor MCP."""

from __future__ import annotations

import hmac

from mcp.server.auth.provider import AccessToken, TokenVerifier


class StaticTokenVerifier(TokenVerifier):
    def __init__(self, token: str) -> None:
        self._token = token

    async def verify_token(self, token: str) -> AccessToken | None:
        expected = self._token
        if not expected:
            return None
        if not hmac.compare_digest(token.encode("utf-8"), expected.encode("utf-8")):
            return None
        return AccessToken(token=token, client_id="mcp-agent", scopes=["gm"])