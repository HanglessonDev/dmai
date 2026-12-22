"""Modelos do módulo de dados (spec 0001, §6.4 e §6.5)."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class DiceErrorCode(str, Enum):
    INVALID_FORMULA = "invalid_formula"
    TOO_MANY_DICE = "too_many_dice"
    EXPRESSION_TOO_LONG = "expression_too_long"
    RATE_LIMITED = "rate_limited"
    INVALID_VISIBILITY = "invalid_visibility"
    MODULE_DISABLED = "module_disabled"
    INTERNAL = "internal"


class DiceError(Exception):
    """Erro de rolagem normalizado (vira dice.error no WS ou HTTP 400 no REST)."""

    def __init__(
        self,
        code: DiceErrorCode,
        message: str,
        position: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.position = position

    def to_payload(self) -> dict[str, Any]:
        return {"code": self.code.value, "message": self.message, "position": self.position}


class DieView(BaseModel):
    die: str  # "d6"
    index: int  # índice 0-based da face
    face: int  # valor (string no record do astragal, int aqui)
    dropped_by: str | None = None  # operador que descartou ("kh") ou None


class RollEnvelope(BaseModel):
    id: int
    created_at: datetime
    author: str
    visibility: Literal["public", "gm_only"] = "public"
    formula: str
    counters: dict[str, int]
    outcomes: dict[str, str | bool]
    summary: str
    dice: list[DieView]
    seed: str
    generator: str
    library_version: str
    packs: dict[str, str]
    record: dict[str, Any]  # JSON astragal-record/1 intacto — fonte de verdade


class RollRequest(BaseModel):
    expr: str
    author: str = ""
    visibility: str = "public"


class VerifyResponse(BaseModel):
    ok: bool
    problems: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def build_summary(
    formula: str,
    counters: dict[str, int],
    outcomes: dict[str, str | bool],
) -> str:
    """Resumo legível: "4d6kh3 → 16" ou "2d6+1 pbta → 7 (pbta.tier: weak hit)"."""
    if "total" in counters:
        value = str(counters["total"])
    elif counters:
        value = ", ".join(f"{name}={amount}" for name, amount in counters.items())
    else:
        value = "—"
    text = f"{formula} → {value}"
    if outcomes:
        parts = ", ".join(f"{name}: {outcome}" for name, outcome in outcomes.items())
        text += f" ({parts})"
    return text


def envelope_from_record(
    record: dict[str, Any],
    *,
    roll_id: int,
    created_at: datetime,
    author: str,
    visibility: str,
    summary: str,
) -> RollEnvelope:
    result = record.get("result") or {}
    counters = {str(k): int(v) for k, v in (result.get("counters") or {}).items()}
    outcomes = dict(result.get("outcomes") or {})
    dice = [
        DieView(
            die=str(entry["die"]),
            index=int(entry["index"]),
            face=int(entry["face"]),
            dropped_by=entry.get("dropped_by"),
        )
        for entry in record.get("dice") or []
    ]
    return RollEnvelope(
        id=roll_id,
        created_at=created_at,
        author=author,
        visibility=visibility,
        formula=str(record.get("formula", "")),
        counters=counters,
        outcomes=outcomes,
        summary=summary,
        dice=dice,
        seed=str(record.get("seed", "")),
        generator=str(record.get("generator", "")),
        library_version=str(record.get("library_version", "")),
        packs={str(k): str(v) for k, v in (record.get("packs") or {}).items()},
        record=record,
    )
