"""Ator e erro de ação compartilhados entre transportes (MCP, REST, WS)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Role = Literal["gm", "player"]
Transport = Literal["mcp", "rest", "ws"]

_ROLES = ("gm", "player")
_TRANSPORTS = ("mcp", "rest", "ws")


def _sanitize_author(author: object) -> str:
    value = str(author or "").strip()[:80]
    return value or "Jogador"


@dataclass(frozen=True)
class Actor:
    client_id: str
    seat_id: str
    role: Role
    transport: Transport
    author: str
    rate_key: str

    def __post_init__(self) -> None:
        if self.role not in _ROLES:
            raise ValueError(f"papel inválido: {self.role!r}")
        if self.transport not in _TRANSPORTS:
            raise ValueError(f"transporte inválido: {self.transport!r}")
        for field_name in ("client_id", "seat_id", "author", "rate_key"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} não pode ser vazio")
        for field_name in ("client_id", "seat_id"):
            value = getattr(self, field_name)
            if value != value.strip():
                raise ValueError(f"{field_name} não pode ter espaços nas pontas")


class ActionError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 400,
        position: int | None = None,
    ) -> None:
        if not isinstance(code, str) or not code.strip():
            raise ValueError("code não pode ser vazio")
        if not isinstance(message, str) or not message.strip():
            raise ValueError("message não pode ser vazio")
        if not 400 <= status_code <= 599:
            raise ValueError("status_code deve estar entre 400 e 599")
        self.code = code
        self.message = message
        self.status_code = status_code
        self.position = position
        super().__init__(f"{code}: {message}")

    def to_payload(self) -> dict[str, object]:
        return {
            "code": self.code,
            "message": self.message,
            "position": self.position,
        }


def mcp_actor(client_id: str, seat_id: str, role: Role) -> Actor:
    return Actor(
        client_id=client_id,
        seat_id=seat_id,
        role=role,
        transport="mcp",
        author=client_id,
        rate_key=f"mcp:{client_id}",
    )


def rest_actor(role: Role, author: object, client_host: object) -> Actor:
    host = str(client_host or "").strip() or "unknown"
    return Actor(
        client_id=f"web-{role}",
        seat_id=f"web-{role}",
        role=role,
        transport="rest",
        author=_sanitize_author(author),
        rate_key=f"rest:{role}:{host}",
    )


def ws_actor(role: Role, author: object, connection_id: str) -> Actor:
    return Actor(
        client_id=f"ws-{role}",
        seat_id=f"ws-{role}",
        role=role,
        transport="ws",
        author=_sanitize_author(author),
        rate_key=f"ws:{connection_id}",
    )


__all__ = [
    "ActionError",
    "Actor",
    "Role",
    "Transport",
    "mcp_actor",
    "rest_actor",
    "ws_actor",
]
