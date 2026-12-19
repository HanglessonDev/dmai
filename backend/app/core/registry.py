"""Registry de módulos internos (ADR 0001).

Módulo é um pacote Python que expõe um `Module` declarativo. O registry
resolve dependências, valida no boot (dependência faltante = erro claro)
e monta apenas os módulos habilitados.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable

from fastapi import FastAPI


class RegistryError(Exception):
    """Erro de configuração/registro de módulos."""


class UnknownModuleError(RegistryError):
    pass


class MissingDependencyError(RegistryError):
    pass


class CircularDependencyError(RegistryError):
    pass


@dataclass(frozen=True)
class Module:
    """Contrato declarativo de um módulo interno."""

    name: str
    version: str = "0.1.0"
    depends_on: tuple[str, ...] = ()
    provides: tuple[str, ...] = ()
    register: Callable[[FastAPI], None] | None = None
    ui_slots: dict[str, str] = field(default_factory=dict)


class Registry:
    def __init__(self) -> None:
        self._modules: dict[str, Module] = {}

    def add(self, module: Module) -> None:
        if module.name in self._modules:
            raise RegistryError(f"módulo duplicado: {module.name!r}")
        self._modules[module.name] = module

    def get(self, name: str) -> Module:
        try:
            return self._modules[name]
        except KeyError:
            raise UnknownModuleError(f"módulo desconhecido: {name!r}") from None

    def names(self) -> list[str]:
        return sorted(self._modules)

    def resolve(self, enabled: Iterable[str]) -> list[Module]:
        """Ordena os módulos habilitados respeitando dependências.

        Dependência faltante ou ciclo levantam erro claro em vez de
        falharem silenciosamente no boot (ADR 0001, item 7).
        """
        requested = list(dict.fromkeys(enabled))
        visited: dict[str, int] = {}  # 1 = visitando, 2 = concluído
        ordered: list[Module] = []

        def visit(name: str, stack: tuple[str, ...]) -> None:
            if visited.get(name) == 2:
                return
            if visited.get(name) == 1:
                cycle = " -> ".join((*stack, name))
                raise CircularDependencyError(f"dependência circular: {cycle}")

            module = self.get(name)
            visited[name] = 1

            for dependency in module.depends_on:
                if dependency not in self._modules:
                    raise MissingDependencyError(
                        f"módulo {name!r} depende de {dependency!r}, que não está registrado"
                    )
                visit(dependency, (*stack, name))

            visited[name] = 2
            ordered.append(module)

        for name in requested:
            visit(name, ())

        return ordered

    def mount(self, app: FastAPI, enabled: Iterable[str]) -> list[Module]:
        """Monta os módulos habilitados na ordem de dependência."""
        mounted = self.resolve(enabled)
        for module in mounted:
            if module.register is not None:
                module.register(app)
        app.state.mounted_modules = [module.name for module in mounted]
        return mounted


DEFAULT_MODULES: tuple[Module, ...] = ()


def build_registry(modules: Iterable[Module] | None = None) -> Registry:
    registry = Registry()
    for module in modules if modules is not None else DEFAULT_MODULES:
        registry.add(module)
    return registry
