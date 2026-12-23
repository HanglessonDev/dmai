"""Testes para configuração do servidor (ADR 0002)."""

import os
from app.config import Settings


def test_enabled_modules_from_env_comma_separated(monkeypatch):
    """VTT_ENABLED_MODULES='initiative,dice,mcp' deve parsear como tupla."""
    monkeypatch.setenv("VTT_ENABLED_MODULES", "initiative,dice,mcp")
    s = Settings()
    assert s.enabled_modules == ("initiative", "dice", "mcp")


def test_enabled_modules_from_env_json_array(monkeypatch):
    """VTT_ENABLED_MODULES='["initiative","dice"]' (JSON) deve parsear como tupla."""
    monkeypatch.setenv("VTT_ENABLED_MODULES", '["initiative","dice"]')
    s = Settings()
    assert s.enabled_modules == ("initiative", "dice")


def test_enabled_modules_from_constructor_list():
    """Passar lista/tupla direto no construtor deve funcionar."""
    s = Settings(enabled_modules=["initiative", "dice"])
    assert s.enabled_modules == ("initiative", "dice")


def test_enabled_modules_from_constructor_tuple():
    """Passar tupla direto no construtor deve funcionar."""
    s = Settings(enabled_modules=("initiative", "dice", "mcp"))
    assert s.enabled_modules == ("initiative", "dice", "mcp")


def test_enabled_modules_default():
    """Default deve ser ('initiative', 'dice', 'mcp')."""
    # Garantir que não há env var interferindo
    os.environ.pop("VTT_ENABLED_MODULES", None)
    s = Settings()
    assert s.enabled_modules == ("initiative", "dice", "mcp")


def test_enabled_modules_env_with_spaces(monkeypatch):
    """VTT_ENABLED_MODULES='initiative, dice , mcp' deve trimar espaços."""
    monkeypatch.setenv("VTT_ENABLED_MODULES", "initiative, dice , mcp")
    s = Settings()
    assert s.enabled_modules == ("initiative", "dice", "mcp")


def test_enabled_modules_env_json_with_spaces(monkeypatch):
    """VTT_ENABLED_MODULES='[ \"initiative\" , \"dice\" ]' deve trimar espaços."""
    monkeypatch.setenv("VTT_ENABLED_MODULES", '[ "initiative" , "dice" ]')
    s = Settings()
    assert s.enabled_modules == ("initiative", "dice")
