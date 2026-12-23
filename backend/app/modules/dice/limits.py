"""Guardas de abuso do módulo de dados (spec 0001, §6.7).

São nossas, independentes dos limites da lib: o astragal limita o número de
dados (`max_dice`), mas não limita faces (`1d1000000` passa).
"""

from __future__ import annotations

import re
import time
from collections.abc import Hashable

from .models import DiceError, DiceErrorCode

MAX_EXPRESSION_LENGTH = 200
MAX_FACES = 1000
MAX_TERMS = 20
MAX_RECORD_BYTES = 64 * 1024

_DIE_FACES_RE = re.compile(r"d(\d+)", re.IGNORECASE)
_RATE_RE = re.compile(r"^\s*(\d+)\s*/\s*(\d+(?:\.\d+)?)s?\s*$")


def parse_rate_limit(text: str) -> tuple[int, float]:
    """Aceita "10/10s" ou "10/10" → (capacidade, janela em segundos)."""
    match = _RATE_RE.match(text or "")
    if not match:
        raise ValueError(f"rate limit inválido: {text!r} (esperado algo como '10/10s')")
    capacity = int(match.group(1))
    window = float(match.group(2))
    if capacity <= 0 or window <= 0:
        raise ValueError(f"rate limit inválido: {text!r} (valores devem ser positivos)")
    return capacity, window


def validate_formula(
    expression: str,
    *,
    max_faces: int = MAX_FACES,
    max_terms: int = MAX_TERMS,
) -> str:
    """Valida o essencial antes de chamar o astragal e devolve o texto normalizado."""
    if not isinstance(expression, str):
        raise DiceError(DiceErrorCode.INVALID_FORMULA, "expressão inválida")
    text = expression.strip()
    if not text:
        raise DiceError(DiceErrorCode.INVALID_FORMULA, "expressão vazia", 0)
    if len(text) > MAX_EXPRESSION_LENGTH:
        raise DiceError(
            DiceErrorCode.EXPRESSION_TOO_LONG,
            f"expressão com mais de {MAX_EXPRESSION_LENGTH} caracteres",
        )
    for faces in _DIE_FACES_RE.findall(text):
        if int(faces) > max_faces:
            raise DiceError(
                DiceErrorCode.INVALID_FORMULA,
                f"dado com mais de {max_faces} faces (d{faces})",
            )
    if text.count("+") + text.count("-") > max_terms:
        raise DiceError(
            DiceErrorCode.INVALID_FORMULA,
            f"expressão com mais de {max_terms} termos",
        )
    return text


class RateLimiter:
    """Token bucket por chave (aqui: id da conexão WebSocket)."""

    def __init__(self, capacity: int, window_seconds: float, *, max_entries: int = 500) -> None:
        self.capacity = capacity
        self.window_seconds = window_seconds
        self._refill_per_second = capacity / window_seconds
        self._max_entries = max_entries
        self._buckets: dict[Hashable, tuple[float, float]] = {}  # chave -> (tokens, atualizado_em)

    def allow(self, key: Hashable, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        if len(self._buckets) > self._max_entries:
            self._prune(now)
        tokens, updated = self._buckets.get(key, (float(self.capacity), now))
        tokens = min(self.capacity, tokens + (now - updated) * self._refill_per_second)
        if tokens >= 1:
            self._buckets[key] = (tokens - 1, now)
            return True
        self._buckets[key] = (tokens, now)
        return False

    def _prune(self, now: float) -> None:
        stale = now - max(self.window_seconds, 60.0) * 10
        self._buckets = {key: value for key, value in self._buckets.items() if value[1] >= stale}
        if len(self._buckets) > self._max_entries:
            self._buckets.clear()
