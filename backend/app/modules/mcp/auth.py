"""Verificador de token MCP via registro de clientes."""

from __future__ import annotations

import hashlib
import hmac
from typing import Iterable

from mcp.server.auth.provider import AccessToken, TokenVerifier

from app.config import McpClientConfig


class RegistryTokenVerifier(TokenVerifier):
    def __init__(
        self,
        clients: Iterable[McpClientConfig],
        *,
        legacy_token: str = "",
    ) -> None:
        self._clients = tuple(clients)
        self._legacy_token = legacy_token
        if self._clients and self._legacy_token:
            raise ValueError("use registro OU legacy_token, não ambos")

    async def verify_token(self, token: str) -> AccessToken | None:
        if not token:
            return None

        if self._clients:
            if len(token) < 32:
                return None
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

            matches: list[McpClientConfig] = []
            for client in self._clients:
                if hmac.compare_digest(token_hash, client.token_sha256):
                    matches.append(client)
            if len(matches) != 1:
                return None
            client = matches[0]
            return AccessToken(
                token="",
                client_id=client.client_id,
                scopes=[
                    "vtt:access",
                    f"role:{client.role}",
                    f"seat:{client.seat_id}",
                ],
                claims={"role": client.role, "seat_id": client.seat_id},
            )

        if self._legacy_token:
            if not hmac.compare_digest(
                token.encode("utf-8"), self._legacy_token.encode("utf-8")
            ):
                return None
            return AccessToken(
                token="",
                client_id="mcp-agent",
                scopes=["vtt:access", "role:gm", "seat:gm"],
                claims={"role": "gm", "seat_id": "gm"},
            )

        return None


class StaticTokenVerifier(RegistryTokenVerifier):
    """Shim temporário até a S04: mantém required_scopes=['gm'] no server.py.

    Sai na S04 quando required_scopes for alterado.
    """

    def __init__(self, token: str) -> None:
        super().__init__((), legacy_token=token)

    async def verify_token(self, token: str) -> AccessToken | None:
        result = await super().verify_token(token)
        if result is not None:
            # Acrescenta scope "gm" temporário para compatibilidade com
            # required_scopes=["gm"] no server.py (S04 remove).
            return AccessToken(
                token=result.token,
                client_id=result.client_id,
                scopes=result.scopes + ["gm"],
                claims=result.claims,
            )
        return None
