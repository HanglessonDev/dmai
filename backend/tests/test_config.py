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


def test_mcp_issuer_url_default():
    """Default do mcp_issuer_url deve ser http://localhost:8000."""
    os.environ.pop("VTT_MCP_ISSUER_URL", None)
    s = Settings()
    assert s.mcp_issuer_url == "http://localhost:8000"


def test_mcp_issuer_url_from_env(monkeypatch):
    """VTT_MCP_ISSUER_URL deve sobrescrever o default."""
    monkeypatch.setenv("VTT_MCP_ISSUER_URL", "https://vtt.exemplo.com")
    s = Settings()
    assert s.mcp_issuer_url == "https://vtt.exemplo.com"


def test_mcp_resource_url_default():
    """Default do mcp_resource_url deve ser http://localhost:8000/mcp/."""
    os.environ.pop("VTT_MCP_RESOURCE_URL", None)
    s = Settings()
    assert s.mcp_resource_url == "http://localhost:8000/mcp/"


def test_mcp_resource_url_from_env(monkeypatch):
    """VTT_MCP_RESOURCE_URL deve sobrescrever o default."""
    monkeypatch.setenv("VTT_MCP_RESOURCE_URL", "https://vtt.exemplo.com/mcp/")
    s = Settings()
    assert s.mcp_resource_url == "https://vtt.exemplo.com/mcp/"
