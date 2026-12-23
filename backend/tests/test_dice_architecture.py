"""Testes de fronteira da arquitetura (adapter/ports)."""

from __future__ import annotations

import ast
import asyncio
from pathlib import Path
from typing import Any

from app.modules.dice.engine import Engine
from app.modules.dice.ports import (
    DiceEngine,
    EngineError,
    EngineErrorCode,
    VerifyResult,
)
from app.modules.dice.service import DiceService
from app.modules.dice.store import MemoryStore

APP_ROOT = Path(__file__).resolve().parents[1] / "app"


def _importers(*prefixes: str) -> set[str]:
    found: set[str] = set()
    for path in APP_ROOT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            if any(name == prefix or name.startswith(f"{prefix}.") for name in names for prefix in prefixes):
                found.add(path.relative_to(APP_ROOT).as_posix())
                break
    return found


def test_only_engine_imports_astragal():
    assert _importers("astragal") == {"modules/dice/engine.py"}


def test_only_store_imports_aiosqlite():
    assert _importers("aiosqlite") == {"modules/dice/store.py"}


def test_engine_satisfies_the_port():
    assert isinstance(Engine(), DiceEngine)


class FakeEngine:
    """Adapter falso: prova que o serviço depende só do Protocol."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str | None]] = []
        self.fail_with: EngineError | None = None

    def roll(self, formula: str, *, seed: str | None = None) -> dict[str, Any]:
        self.calls.append((formula, seed))
        if self.fail_with is not None:
            raise self.fail_with
        return {
            "format": "astragal-record/1",
            "formula": formula,
            "result": {"counters": {"total": 4}, "outcomes": {"fake.tier": "ok"}},
            "dice": [{"die": "d6", "index": 3, "face": "4", "dropped_by": None}],
            "seed": seed or "fake-seed",
            "generator": "fake/1",
            "library_version": "fake-1",
            "packs": {"core": "fake-1"},
        }

    def verify(self, record: dict[str, Any]) -> VerifyResult:
        ok = record.get("generator") == "fake/1"
        return VerifyResult(ok=ok, problems=() if ok else ("adulterado",), warnings=())

    def info(self) -> dict[str, Any]:
        return {"library": "fake", "library_version": "fake-1", "packs": ["core"]}


def test_service_uses_only_the_injected_engine_port():
    async def scenario():
        engine = FakeEngine()
        service = DiceService(MemoryStore(), engine=engine)

        roll = await service.roll("1d6", author="Ana", seed="s-1")
        assert engine.calls == [("1d6", "s-1")]
        assert roll.formula == "1d6"
        assert roll.counters == {"total": 4}
        assert roll.outcomes == {"fake.tier": "ok"}
        assert roll.library_version == "fake-1"
        assert roll.dice[0].face == 4

        verified = await service.verify(roll.id)
        assert verified is not None and verified.ok is True

        engine.fail_with = EngineError(
            EngineErrorCode.TOO_MANY_DICE, "dados demais"
        )
        try:
            await service.roll("99d6")
        except Exception as exc:  # noqa: BLE001
            assert getattr(exc, "code", None).value == "too_many_dice"
        else:
            raise AssertionError("deveria propagar DiceError")
    asyncio.run(scenario())

def test_cross_module_imports_only_via_public_package():
    """Módulo não importa submódulo interno de outro módulo.
    Adapter com depends_on (ex.: mcp) pode importar a API pública do
    pacote (`app.modules.dice`), nunca `app.modules.dice.models`.
    """
    violations = []
    modules_root = APP_ROOT / "modules"
    for path in modules_root.rglob("*.py"):
        source_module = path.relative_to(modules_root).parts[0]
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                parts = name.split(".")
                if len(parts) >= 3 and parts[:2] == ["app", "modules"]:
                    target_module = parts[2]
                    if target_module != source_module and len(parts) > 3:
                        violations.append(f"{path.relative_to(APP_ROOT)} -> {name}")
    assert violations == []
