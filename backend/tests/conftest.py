import os
from pathlib import Path
import pytest

from app.config import Settings
from app.main import create_app


@pytest.fixture
def make_dice_app(tmp_path, monkeypatch):
    """Fábrica de apps com SQLite isolado e sem vazar env/.env local."""
    for key in list(os.environ):
        if key.startswith("VTT_"):
            monkeypatch.delenv(key, raising=False)
    def factory(**overrides):
        settings = Settings(
            _env_file=None,
            frontend_dist=Path(overrides.pop("frontend_dist", "__missing_dist__")),
            database_url=overrides.pop(
                "database_url",
                f"sqlite:///{tmp_path / 'vtt-test.db'}",
            ),
            **overrides,
        )
        return create_app(settings)

    return factory
