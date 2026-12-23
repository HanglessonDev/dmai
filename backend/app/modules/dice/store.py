"""Persistência do módulo de dados (spec 0001, §6.6).

O módulo é dono da tabela `dice_rolls`. SQLite via `aiosqlite`; se o
`database_url` não for SQLite, cai para um ring buffer em memória.
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol

import aiosqlite

from app.config import BACKEND_ROOT

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS dice_rolls (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at        TEXT    NOT NULL,
  author            TEXT    NOT NULL,
  visibility        TEXT    NOT NULL DEFAULT 'public',
  formula           TEXT    NOT NULL,
  counters_json     TEXT    NOT NULL,
  summary           TEXT    NOT NULL,
  record_json       TEXT    NOT NULL,
  library_version   TEXT    NOT NULL,
  verified          INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS dice_rolls_created_at ON dice_rolls(created_at DESC);
"""

_COLUMNS = (
    "id, created_at, author, visibility, formula, counters_json, "
    "summary, record_json, library_version, verified"
)


@dataclass(frozen=True)
class StoredRoll:
    id: int
    created_at: str
    author: str
    visibility: str
    formula: str
    counters_json: str
    summary: str
    record_json: str
    library_version: str
    verified: bool


class RollStore(Protocol):
    async def add(
        self,
        *,
        created_at: str,
        author: str,
        visibility: str,
        formula: str,
        counters_json: str,
        summary: str,
        record_json: str,
        library_version: str,
    ) -> int: ...

    async def list(
        self, *, limit: int, before_id: int | None, include_private: bool = True
    ) -> list[StoredRoll]: ...

    async def get(self, roll_id: int) -> StoredRoll | None: ...

    async def set_verified(self, roll_id: int, verified: bool) -> None: ...


def _row_to_stored(row: tuple) -> StoredRoll:
    return StoredRoll(
        id=int(row[0]),
        created_at=str(row[1]),
        author=str(row[2]),
        visibility=str(row[3]),
        formula=str(row[4]),
        counters_json=str(row[5]),
        summary=str(row[6]),
        record_json=str(row[7]),
        library_version=str(row[8]),
        verified=bool(row[9]),
    )


class SqliteStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        try:
            connection.executescript(SCHEMA)
            connection.execute("PRAGMA journal_mode=WAL")
            connection.commit()
        finally:
            connection.close()

    async def add(
        self,
        *,
        created_at: str,
        author: str,
        visibility: str,
        formula: str,
        counters_json: str,
        summary: str,
        record_json: str,
        library_version: str,
    ) -> int:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                "INSERT INTO dice_rolls (created_at, author, visibility, formula, "
                "counters_json, summary, record_json, library_version, verified) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)",
                (
                    created_at,
                    author,
                    visibility,
                    formula,
                    counters_json,
                    summary,
                    record_json,
                    library_version,
                ),
            )
            await db.commit()
            return int(cursor.lastrowid)

    async def list(
        self, *, limit: int, before_id: int | None, include_private: bool = True
    ) -> list[StoredRoll]:
        clauses: list[str] = []
        params: list[object] = []
        if before_id is not None:
            clauses.append("id < ?")
            params.append(before_id)
        if not include_private:
            clauses.append("visibility = 'public'")
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                f"SELECT {_COLUMNS} FROM dice_rolls{where} ORDER BY id DESC LIMIT ?",
                tuple(params),
            )
            rows = await cursor.fetchall()
        return [_row_to_stored(row) for row in rows]

    async def get(self, roll_id: int) -> StoredRoll | None:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                f"SELECT {_COLUMNS} FROM dice_rolls WHERE id = ?",
                (roll_id,),
            )
            row = await cursor.fetchone()
        return _row_to_stored(row) if row is not None else None

    async def set_verified(self, roll_id: int, verified: bool) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE dice_rolls SET verified = ? WHERE id = ?",
                (1 if verified else 0, roll_id),
            )
            await db.commit()


class MemoryStore:
    """Ring buffer em memória (fallback quando o database_url não é SQLite)."""

    def __init__(self, max_entries: int = 200) -> None:
        self._rows: list[StoredRoll] = []
        self._next_id = 1
        self._max_entries = max_entries

    async def add(
        self,
        *,
        created_at: str,
        author: str,
        visibility: str,
        formula: str,
        counters_json: str,
        summary: str,
        record_json: str,
        library_version: str,
    ) -> int:
        roll_id = self._next_id
        self._next_id += 1
        self._rows.append(
            StoredRoll(
                id=roll_id,
                created_at=created_at,
                author=author,
                visibility=visibility,
                formula=formula,
                counters_json=counters_json,
                summary=summary,
                record_json=record_json,
                library_version=library_version,
                verified=False,
            )
        )
        if len(self._rows) > self._max_entries:
            del self._rows[: len(self._rows) - self._max_entries]
        return roll_id

    async def list(
        self, *, limit: int, before_id: int | None, include_private: bool = True
    ) -> list[StoredRoll]:
        rows = [
            row
            for row in reversed(self._rows)
            if (before_id is None or row.id < before_id)
            and (include_private or row.visibility == "public")
        ]
        return rows[:limit]

    async def get(self, roll_id: int) -> StoredRoll | None:
        for row in self._rows:
            if row.id == roll_id:
                return row
        return None

    async def set_verified(self, roll_id: int, verified: bool) -> None:
        for index, row in enumerate(self._rows):
            if row.id == roll_id:
                self._rows[index] = replace(row, verified=verified)
                return


def make_store(database_url: str) -> RollStore:
    prefix = "sqlite:///"
    if database_url.startswith(prefix):
        raw = database_url[len(prefix) :]
        path = Path(raw).expanduser()
        if not path.is_absolute():
            path = (BACKEND_ROOT / path).resolve()
        return SqliteStore(path)
    log.warning(
        "database_url %r não é SQLite; o módulo dice usará ring buffer em memória",
        database_url,
    )
    return MemoryStore()
