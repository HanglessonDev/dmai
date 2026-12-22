"""Adapter do astragal — único arquivo do módulo que importa a lib.

Trocar de biblioteca = reescrever este arquivo (spec 0001, §11). O contrato
que o serviço enxerga está em `ports.py` (`DiceEngine` / `EngineError`).
"""

from __future__ import annotations

from typing import Any

import astragal
from astragal import FormulaSyntaxError, RollError, RollRecord, Roller, verify
from astragal.packs import SHIPPED, load_shipped

from .ports import EngineError, EngineErrorCode, VerifyResult

ERROR_INVALID_FORMULA = EngineErrorCode.INVALID_FORMULA
ERROR_TOO_MANY_DICE = EngineErrorCode.TOO_MANY_DICE


class Engine:
    def __init__(self, *, max_dice: int = 100) -> None:
        self._roller = Roller(
            [load_shipped(name) for name in SHIPPED],
            max_dice=max_dice,
        )
        self._packs = ["core", *SHIPPED]

    def roll(self, formula: str, *, seed: str | None = None) -> dict[str, Any]:
        """Rola e devolve o record `astragal-record/1` como dict."""
        try:
            record = self._roller.roll_record(formula, seed=seed)
        except FormulaSyntaxError as exc:
            # inclui FormulaCheckError (subclasse)
            raise EngineError(ERROR_INVALID_FORMULA, exc.message, exc.position) from exc
        except RollError as exc:
            message = str(exc)
            code = (
                ERROR_TOO_MANY_DICE
                if "more than" in message and "dice" in message
                else ERROR_INVALID_FORMULA
            )
            raise EngineError(code, message) from exc
        return record.to_dict()

    def verify(self, record: dict[str, Any]) -> VerifyResult:
        try:
            result = verify(RollRecord.from_dict(record))
        except Exception as exc:  # noqa: BLE001 - record corrompido não pode derrubar a rota
            return VerifyResult(ok=False, problems=(str(exc),), warnings=())
        return VerifyResult(
            ok=bool(result.ok),
            problems=tuple(result.problems),
            warnings=tuple(result.warnings),
        )

    def info(self) -> dict[str, Any]:
        return {
            "library": "astragal",
            "library_version": getattr(astragal, "__version__", "desconhecida"),
            "packs": list(self._packs),
        }
