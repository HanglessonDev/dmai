from pathlib import Path

import pytest

from app.config import Settings
from app.main import create_app


@pytest.fixture
def make_dice_app(tmp_path):
    """Fábrica de apps com SQLite isolado em tmp_path."""

    def factory(**overrides):
        settings = Settings(
            frontend_dist=Path(overrides.pop("frontend_dist", "__missing_dist__")),
            database_url=overrides.pop(
                "database_url",
                f"sqlite:///{tmp_path / 'vtt-test.db'}",
            ),
            **overrides,
        )
        return create_app(settings)

    return factory
