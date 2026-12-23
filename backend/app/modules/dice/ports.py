"""Portas do módulo de dados: contrato entre o domínio e bibliotecas externas.

O serviço e as rotas dependem apenas destes tipos. O adapter concreto
(`engine.py`) é o único arquivo que importa o `astragal`; trocar de lib =
escrever outro adapter e injetá-lo no composition root (`__init__.py`).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol, runtime_checkable


class EngineErrorCode(str, Enum):
    INVALID_FORMULA = "invalid_formula"
    TOO_MANY_DICE = "too_many_dice"


class EngineError(Exception):
    """Erro normalizado do motor (o serviço converte em DiceError)."""

    def __init__(
        self,
        code: EngineErrorCode | str,
        message: str,
        position: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = EngineErrorCode(code)
        self.message = message
        self.position = position


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    problems: tuple[str, ...]
    warnings: tuple[str, ...]


@runtime_checkable
class DiceEngine(Protocol):
    """Porta do motor de rolagem.

    O `record` devolvido por `roll` é o formato canônico desta versão
    (`astragal-record/1`); um adapter novo deve emitir/consumir o mesmo
    contrato ou traduzir na fronteira.
    """

    def roll(self, formula: str, *, seed: str | None = None) -> dict[str, Any]: ...

    def verify(self, record: dict[str, Any]) -> VerifyResult: ...

    def info(self) -> dict[str, Any]: ...
