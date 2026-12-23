"""Configuração do servidor (ADR 0002: local-first, SQLite local / Postgres nuvem)."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# backend/app/config.py -> backend/ -> raiz do repo
BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]


class McpClientConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    client_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")
    seat_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")
    role: Literal["gm", "player"]
    token_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="VTT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Módulos internos ativos (ADR 0001). Aceita lista ou "a,b".
    enabled_modules: Annotated[tuple[str, ...], NoDecode] = ("initiative", "dice", "mcp")

    # Servidor MCP (fase 1): token Bearer estático; vazio rejeita tudo.
    mcp_token: str = Field(default="", max_length=512)
    # VTT_MCP_TOKENS: JSON com clientes e token_sha256 (hash, nunca token puro).
    mcp_tokens: tuple[McpClientConfig, ...] = Field(default=(), max_length=64)
    # Issuer/resource OAuth do servidor MCP; metadata.
    mcp_issuer_url: str = "http://localhost:8000"
    mcp_resource_url: str = "http://localhost:8000/mcp/"

    # Módulo dice (spec 0001, §6.8)
    dice_max_dice: int = Field(default=100, ge=1, le=1000)
    dice_rate_limit: str = "10/10s"
    dice_3d: Literal["off", "on", "auto"] = "auto"

    # "sqlite:///./vtt.db" no modo local; postgresql+psycopg://... na nuvem.
    database_url: str = f"sqlite:///{BACKEND_ROOT / 'vtt.db'}"

    frontend_dist: Path = REPO_ROOT / "frontend" / "dist"
    assets_dir: Path = BACKEND_ROOT / "assets"

    # Um worker por container; escala horizontal por afinidade de sala.
    max_connections: int = Field(default=200, ge=1, le=10000)

    @field_validator("enabled_modules", mode="before")
    @classmethod
    def _split_modules(cls, value: object) -> object:
        if isinstance(value, str):
            if value.startswith("["):
                parsed = json.loads(value)
                return tuple(str(item).strip() for item in parsed if str(item).strip())
            return tuple(part.strip() for part in value.split(",") if part.strip())
        return value

    @model_validator(mode="after")
    def _validate_mcp_tokens(self) -> "Settings":
        if self.mcp_token and self.mcp_tokens:
            raise ValueError("use mcp_token OU mcp_tokens, não ambos")
        hashes: set[str] = set()
        by_client: dict[str, McpClientConfig] = {}
        by_seat: dict[str, str] = {}
        for client in self.mcp_tokens:
            if client.token_sha256 in hashes:
                raise ValueError(f"token_sha256 repetido para {client.client_id}")
            hashes.add(client.token_sha256)
            previous = by_client.get(client.client_id)
            if previous is not None and (
                previous.role != client.role or previous.seat_id != client.seat_id
            ):
                raise ValueError(
                    f"client_id {client.client_id} com papel ou assento diferente"
                )
            by_client[client.client_id] = client
            seat_owner = by_seat.get(client.seat_id)
            if seat_owner is not None and seat_owner != client.client_id:
                raise ValueError(
                    f"seat_id {client.seat_id} já pertence a {seat_owner}"
                )
            by_seat[client.seat_id] = client.client_id
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
