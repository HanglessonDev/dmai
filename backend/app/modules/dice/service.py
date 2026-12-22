"""Serviço do módulo de dados: API pública para outros módulos, WS e REST (spec 0001, §6.2)."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from .limits import MAX_FACES, MAX_RECORD_BYTES, MAX_TERMS, validate_formula
from .models import (
    DiceError,
    DiceErrorCode,
    RollEnvelope,
    VerifyResponse,
    build_summary,
    envelope_from_record,
)
from .ports import DiceEngine, EngineError
from .store import RollStore, StoredRoll

log = logging.getLogger(__name__)

DEFAULT_AUTHOR = "Jogador"
MAX_AUTHOR_LENGTH = 80
MAX_HISTORY_LIMIT = 200
SUPPORTED_VISIBILITIES = ("public", "gm_only")


def sanitize_author(author: object) -> str:
    text = str(author or "").strip()[:MAX_AUTHOR_LENGTH]
    return text or DEFAULT_AUTHOR


class DiceService:
    def __init__(
        self,
        store: RollStore,
        *,
        engine: DiceEngine,
        max_faces: int = MAX_FACES,
        max_terms: int = MAX_TERMS,
    ) -> None:
        self._store = store
        self._engine = engine
        self._max_faces = max_faces
        self._max_terms = max_terms

    async def roll(
        self,
        formula: str,
        *,
        author: object = None,
        visibility: str = "public",
        seed: str | None = None,
    ) -> RollEnvelope:
        if visibility not in SUPPORTED_VISIBILITIES:
            raise DiceError(
                DiceErrorCode.INVALID_VISIBILITY,
                "visibilidade inválida (use 'public' ou 'gm_only')",
            )
        clean_author = sanitize_author(author)
        text = validate_formula(
            formula,
            max_faces=self._max_faces,
            max_terms=self._max_terms,
        )
        try:
            record = self._engine.roll(text, seed=seed)
        except EngineError as exc:
            raise DiceError(DiceErrorCode(exc.code.value), exc.message, exc.position) from exc

        result = record.get("result") or {}
        counters = {str(k): int(v) for k, v in (result.get("counters") or {}).items()}
        outcomes = dict(result.get("outcomes") or {})
        stored_formula = str(record.get("formula", text))
        summary = build_summary(stored_formula, counters, outcomes)
        record_json = json.dumps(record, ensure_ascii=False)
        if len(record_json.encode("utf-8")) > MAX_RECORD_BYTES:
            raise DiceError(
                DiceErrorCode.INVALID_FORMULA,
                f"registro da rolagem excede {MAX_RECORD_BYTES // 1024} KB",
            )
        created_at = datetime.now(timezone.utc)
        roll_id = await self._store.add(
            created_at=created_at.isoformat(),
            author=clean_author,
            visibility=visibility,
            formula=stored_formula,
            counters_json=json.dumps(counters, ensure_ascii=False),
            summary=summary,
            record_json=record_json,
            library_version=str(record.get("library_version", "")),
        )
        return envelope_from_record(
            record,
            roll_id=roll_id,
            created_at=created_at,
            author=clean_author,
            visibility=visibility,
            summary=summary,
        )

    async def history(
        self,
        *,
        limit: int = 50,
        before_id: int | None = None,
        include_private: bool = True,
    ) -> list[RollEnvelope]:
        limit = max(1, min(int(limit), MAX_HISTORY_LIMIT))
        rows = await self._store.list(
            limit=limit,
            before_id=before_id,
            include_private=include_private,
        )
        return [_envelope_from_row(row) for row in rows]

    async def get(
        self, roll_id: int, *, include_private: bool = True
    ) -> RollEnvelope | None:
        row = await self._store.get(roll_id)
        if row is None:
            return None
        if not include_private and row.visibility != "public":
            return None
        return _envelope_from_row(row)

    async def verify(
        self, roll_id: int, *, include_private: bool = True
    ) -> VerifyResponse | None:
        row = await self._store.get(roll_id)
        if row is None:
            return None
        if not include_private and row.visibility != "public":
            return None
        result = self._engine.verify(json.loads(row.record_json))
        if result.ok != row.verified:
            await self._store.set_verified(roll_id, result.ok)
        return VerifyResponse(
            ok=result.ok,
            problems=list(result.problems),
            warnings=list(result.warnings),
        )

    def info(self) -> dict[str, Any]:
        return self._engine.info()


def _envelope_from_row(row: StoredRoll) -> RollEnvelope:
    record = json.loads(row.record_json)
    return envelope_from_record(
        record,
        roll_id=row.id,
        created_at=datetime.fromisoformat(row.created_at),
        author=row.author,
        visibility=row.visibility,
        summary=row.summary,
    )
