"""Idempotência persistente em core (spec 0003, S06).

API síncrona de propósito. Não usa async nem módulos de domínio.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sqlite3
import threading
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Mapping, Protocol

from app.config import BACKEND_ROOT
from app.core.actors import ActionError

IDEMPOTENCY_TTL = timedelta(hours=24)


def normalize_idempotency_key(key: str | None) -> str | None:
    if key is None:
        return None
    stripped = key.strip()
    if not stripped:
        return None
    if len(stripped) > 128:
        raise ActionError(
            "invalid_idempotency_key",
            "chave de idempotência inválida",
            status_code=400,
        )
    return stripped


def hash_idempotency_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _canonical_json(args: Mapping[str, object] | None) -> str:
    clean = dict(args or {})
    return json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def hash_request(args: Mapping[str, object] | None = None) -> str:
    return hashlib.sha256(_canonical_json(args).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class IdempotencyRecord:
    client_id: str
    action: str
    key_hash: str
    request_hash: str
    response_json: str
    created_at: str
    expires_at: str


class IdempotencyStore(Protocol):
    lock: asyncio.Lock

    def lookup(
        self,
        *,
        client_id: str,
        action: str,
        key: str | None,
        args: Mapping[str, object] | None = None,
    ) -> dict[str, object] | None:
        ...

    def save(
        self,
        *,
        client_id: str,
        action: str,
        key: str | None,
        args: Mapping[str, object] | None = None,
        response: Mapping[str, object],
    ) -> None:
        ...


class MemoryIdempotencyStore:
    def __init__(self, now: Callable[[], datetime] | None = None) -> None:
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._lock = threading.Lock()
        self._async_lock = asyncio.Lock()
        self._records: dict[tuple[str, str, str], IdempotencyRecord] = {}

    @property
    def lock(self) -> asyncio.Lock:
        return self._async_lock

    def lookup(
        self,
        *,
        client_id: str,
        action: str,
        key: str | None,
        args: Mapping[str, object] | None = None,
    ) -> dict[str, object] | None:
        if not client_id or not client_id.strip():
            raise ValueError("client_id não pode ser vazio")
        if not action or not action.strip():
            raise ValueError("action não pode ser vazia")

        normalized_key = normalize_idempotency_key(key)
        if normalized_key is None:
            return None

        key_hash = hash_idempotency_key(normalized_key)
        request_hash = hash_request(args)
        composite_key = (client_id, action, key_hash)

        with self._lock:
            record = self._records.get(composite_key)
            if record is None:
                return None

            now = self._now()
            expires_at = datetime.fromisoformat(record.expires_at)
            if expires_at <= now:
                del self._records[composite_key]
                return None

            if record.request_hash != request_hash:
                raise ActionError(
                    "idempotency_conflict",
                    "chave de idempotência reutilizada com argumentos diferentes",
                    status_code=409,
                )

            return json.loads(record.response_json)

    def save(
        self,
        *,
        client_id: str,
        action: str,
        key: str | None,
        args: Mapping[str, object] | None = None,
        response: Mapping[str, object],
    ) -> None:
        if not client_id or not client_id.strip():
            raise ValueError("client_id não pode ser vazio")
        if not action or not action.strip():
            raise ValueError("action não pode ser vazia")

        normalized_key = normalize_idempotency_key(key)
        if normalized_key is None:
            return

        key_hash = hash_idempotency_key(normalized_key)
        request_hash = hash_request(args)
        response_json = _canonical_json(response)
        now = self._now()
        created_at = now.isoformat()
        expires_at = (now + IDEMPOTENCY_TTL).isoformat()
        composite_key = (client_id, action, key_hash)

        with self._lock:
            existing = self._records.get(composite_key)
            if existing is not None:
                existing_expires = datetime.fromisoformat(existing.expires_at)
                if existing_expires <= now:
                    pass  # expirado, pode sobrescrever
                elif existing.request_hash != request_hash:
                    raise ActionError(
                        "idempotency_conflict",
                        "chave de idempotência reutilizada com argumentos diferentes",
                        status_code=409,
                    )
                # mesmo request_hash: renova expiração

            record = IdempotencyRecord(
                client_id=client_id,
                action=action,
                key_hash=key_hash,
                request_hash=request_hash,
                response_json=response_json,
                created_at=created_at,
                expires_at=expires_at,
            )
            self._records[composite_key] = record


class SqliteIdempotencyStore:
    def __init__(
        self, path: Path | str, now: Callable[[], datetime] | None = None
    ) -> None:
        self._path = Path(path)
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._lock = threading.Lock()
        self._async_lock = asyncio.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @property
    def lock(self) -> asyncio.Lock:
        return self._async_lock

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS core_idempotency (
                  client_id TEXT NOT NULL,
                  action TEXT NOT NULL,
                  key_hash TEXT NOT NULL,
                  request_hash TEXT NOT NULL,
                  response_json TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  expires_at TEXT NOT NULL,
                  PRIMARY KEY (client_id, action, key_hash)
                );
                """
            )

    def lookup(
        self,
        *,
        client_id: str,
        action: str,
        key: str | None,
        args: Mapping[str, object] | None = None,
    ) -> dict[str, object] | None:
        if not client_id or not client_id.strip():
            raise ValueError("client_id não pode ser vazio")
        if not action or not action.strip():
            raise ValueError("action não pode ser vazia")

        normalized_key = normalize_idempotency_key(key)
        if normalized_key is None:
            return None

        key_hash = hash_idempotency_key(normalized_key)
        request_hash = hash_request(args)

        with self._lock:
            with closing(self._connect()) as conn, conn:
                row = conn.execute(
                    """
                    SELECT request_hash, response_json, expires_at
                    FROM core_idempotency
                    WHERE client_id = ? AND action = ? AND key_hash = ?
                    """,
                    (client_id, action, key_hash),
                ).fetchone()

            if row is None:
                return None

            now = self._now()
            expires_at = datetime.fromisoformat(row["expires_at"])
            if expires_at <= now:
                with closing(self._connect()) as conn, conn:
                    conn.execute(
                        """
                        DELETE FROM core_idempotency
                        WHERE client_id = ? AND action = ? AND key_hash = ?
                        """,
                        (client_id, action, key_hash),
                    )
                return None

            if row["request_hash"] != request_hash:
                raise ActionError(
                    "idempotency_conflict",
                    "chave de idempotência reutilizada com argumentos diferentes",
                    status_code=409,
                )

            return json.loads(row["response_json"])

    def save(
        self,
        *,
        client_id: str,
        action: str,
        key: str | None,
        args: Mapping[str, object] | None = None,
        response: Mapping[str, object],
    ) -> None:
        if not client_id or not client_id.strip():
            raise ValueError("client_id não pode ser vazio")
        if not action or not action.strip():
            raise ValueError("action não pode ser vazia")

        normalized_key = normalize_idempotency_key(key)
        if normalized_key is None:
            return

        key_hash = hash_idempotency_key(normalized_key)
        request_hash = hash_request(args)
        response_json = _canonical_json(response)
        now = self._now()
        created_at = now.isoformat()
        expires_at = (now + IDEMPOTENCY_TTL).isoformat()

        with self._lock:
            with closing(self._connect()) as conn, conn:
                existing = conn.execute(
                    """
                    SELECT request_hash, expires_at
                    FROM core_idempotency
                    WHERE client_id = ? AND action = ? AND key_hash = ?
                    """,
                    (client_id, action, key_hash),
                ).fetchone()

                if existing is not None:
                    existing_expires = datetime.fromisoformat(existing["expires_at"])
                    if existing_expires <= now:
                        pass  # expirado, pode sobrescrever
                    elif existing["request_hash"] != request_hash:
                        raise ActionError(
                            "idempotency_conflict",
                            "chave de idempotência reutilizada com argumentos diferentes",
                            status_code=409,
                        )
                    # mesmo request_hash: renova expiração

                conn.execute(
                    """
                    INSERT OR REPLACE INTO core_idempotency
                    (client_id, action, key_hash, request_hash, response_json,
                     created_at, expires_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        client_id,
                        action,
                        key_hash,
                        request_hash,
                        response_json,
                        created_at,
                        expires_at,
                    ),
                )


def make_idempotency_store(database_url: str) -> IdempotencyStore:
    if database_url.startswith("sqlite:///"):
        raw = database_url[len("sqlite:///") :]
        path = Path(raw)
        if not path.is_absolute():
            path = BACKEND_ROOT / path
        return SqliteIdempotencyStore(path)
    return MemoryIdempotencyStore()


__all__ = [
    "IDEMPOTENCY_TTL",
    "IdempotencyStore",
    "MemoryIdempotencyStore",
    "SqliteIdempotencyStore",
    "make_idempotency_store",
    "normalize_idempotency_key",
    "hash_idempotency_key",
    "hash_request",
]