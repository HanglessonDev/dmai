from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.registry import (
    CircularDependencyError,
    MissingDependencyError,
    Module,
    Registry,
    UnknownModuleError,
)


def make_registry() -> Registry:
    registry = Registry()
    calls: list[str] = []

    def make(name: str, deps: tuple[str, ...] = ()) -> Module:
        def register(app: FastAPI) -> None:
            calls.append(name)

        return Module(name=name, depends_on=deps, register=register)

    registry.calls = calls  # type: ignore[attr-defined]
    registry.add(make("base"))
    registry.add(make("fight", ("base",)))
    registry.add(make("ui", ("fight",)))
    return registry


def test_resolve_orders_dependencies_first():
    registry = make_registry()
    ordered = registry.resolve(["ui", "base"])
    assert [module.name for module in ordered] == ["base", "fight", "ui"]


def test_enabling_module_pulls_registered_dependencies():
    registry = make_registry()
    ordered = registry.resolve(["fight"])
    assert [module.name for module in ordered] == ["base", "fight"]


def test_missing_dependency_is_clear_error():
    registry = Registry()
    registry.add(Module(name="fight", depends_on=("base",)))
    try:
        registry.resolve(["fight"])
    except MissingDependencyError as error:
        assert "fight" in str(error) and "base" in str(error)
    else:
        raise AssertionError("deveria ter levantado MissingDependencyError")


def test_unknown_module_is_clear_error():
    registry = make_registry()
    try:
        registry.resolve(["nao-existe"])
    except UnknownModuleError as error:
        assert "nao-existe" in str(error)
    else:
        raise AssertionError("deveria ter levantado UnknownModuleError")


def test_circular_dependency_is_clear_error():
    registry = Registry()
    registry.add(Module(name="a", depends_on=("b",)))
    registry.add(Module(name="b", depends_on=("a",)))
    try:
        registry.resolve(["a"])
    except CircularDependencyError as error:
        assert "a -> b -> a" in str(error)
    else:
        raise AssertionError("deveria ter levantado CircularDependencyError")


def test_mount_only_registers_enabled_modules():
    registry = make_registry()
    app = FastAPI()
    mounted = registry.mount(app, ["base", "fight"])
    assert [module.name for module in mounted] == ["base", "fight"]
    assert registry.calls == ["base", "fight"]  # type: ignore[attr-defined]
    assert app.state.mounted_modules == ["base", "fight"]


def test_duplicate_module_is_rejected():
    registry = Registry()
    registry.add(Module(name="x"))
    try:
        registry.add(Module(name="x"))
    except Exception as error:  # noqa: BLE001
        assert "duplicado" in str(error)
    else:
        raise AssertionError("deveria ter rejeitado módulo duplicado")
