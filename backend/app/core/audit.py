"""Auditoria persistente em core (spec 0003, S05).

API síncrona de propósito. Não usa async nem módulos de domínio.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping, Protocol

from app.config import BACKEND_ROOT
from app.core.actors import Actor

SENSITIVE_KEYS = {
    "token",
    "token_sha256",
    "authorization",
    "cookie",
    "password",
    "secret",
    "seed",
}

MAX_STRING_LEN = 200
MAX_LIST_ITEMS = 20


def _sanitize_value(value: object) -> object:
    if isinstance(value, Mapping):
        return _sanitize_mapping(value)
    if isinstance(value, (list, tuple)):
        return [_sanitize_value(item) for item in list(value)[:MAX_LIST_ITEMS]]
    if value is None or isinstance(value, (bool, int, float, str)):
        if isinstance(value, str):
            return value[:MAX_STRING_LEN]
        return value
    return str(value)[:MAX_STRING_LEN]


def _sanitize_mapping(mapping: Mapping[str, object]) -> dict[str, object]:
    sanitized: dict[str, object] = {}
    for key, value in mapping.items():
        if str(key).strip().lower() in SENSITIVE_KEYS:
            continue
        sanitized[str(key)] = _sanitize_value(value)
    return sanitized


def _args_json(args: Mapping[str, object] | None) -> str:
    clean = _sanitize_mapping(dict(args or {}))
    return json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _hash_key(idempotency_key: str | None) -> str | None:
    if not idempotency_key or not idempotency_key.strip():
        return None
    return hashlib.sha256(idempotency_key.strip().encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class AuditEntry:
    id: int
    created_at: str
    client_id: str
    seat_id: str
    role: str
    transport: str
    action: str
    args_json: str
    status: str
    result_ref: str | None
    error_code: str | None
    idempotency_key_hash: str | None


class AuditLog(Protocol):
    def start(
        self,
        actor: Actor,
        *,
        action: str,
        args: Mapping[str, object] | None = None,
        idempotency_key: str | None = None,
    ) -> int:
        ...

    def finish(
        self,
        entry_id: int,
        *,
        status: str,
        result_ref: str | None = None,
        error_code: str | None = None,
    ) -> None:
        ...

    def recent(self, limit: int = 50) -> list[AuditEntry]:
        ...


class MemoryAuditLog:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[int, AuditEntry] = {}
        self._next_id = 1

    def start(
        self,
        actor: Actor,
        *,
        action: str,
        args: Mapping[str, object] | None = None,
        idempotency_key: str | None = None,
    ) -> int:
        with self._lock:
            return self._start_locked(
                actor,
                action=action,
                args=args,
                idempotency_key=idempotency_key,
            )

    def _start_locked(
        self,
        actor: Actor,
        *,
        action: str,
        args: Mapping[str, object] | None = None,
        idempotency_key: str | None = None,
    ) -> int:
        if not action or not action.strip():
            raise ValueError("action não pode ser vazia")
        created_at = datetime.now(timezone.utc).isoformat()
        entry_id = self._next_id
        self._next_id += 1
        entry = AuditEntry(
            id=entry_id,
            created_at=created_at,
            client_id=actor.client_id,
            seat_id=actor.seat_id,
            role=actor.role,
            transport=actor.transport,
            action=action.strip(),
            args_json=_args_json(args),
            status="started",
            result_ref=None,
            error_code=None,
            idempotency_key_hash=_hash_key(idempotency_key),
        )
        self._entries[entry_id] = entry
        return entry_id

    def finish(
        self,
        entry_id: int,
        *,
        status: str,
        result_ref: str | None = None,
        error_code: str | None = None,
    ) -> None:
        with self._lock:
            self._finish_locked(
                entry_id, status=status, result_ref=result_ref, error_code=error_code
            )

    def _finish_locked(
        self,
        entry_id: int,
        *,
        status: str,
        result_ref: str | None = None,
        error_code: str | None = None,
    ) -> None:
        if status not in ("ok", "error", "replayed"):
            raise ValueError("status deve ser ok, error ou replayed")
        entry = self._entries.get(entry_id)
        if entry is None:
            raise ValueError(f"entrada {entry_id} não encontrada")
        self._entries[entry_id] = AuditEntry(
            id=entry.id,
            created_at=entry.created_at,
            client_id=entry.client_id,
            seat_id=entry.seat_id,
            role=entry.role,
            transport=entry.transport,
            action=entry.action,
            args_json=entry.args_json,
            status=status,
            result_ref=result_ref,
            error_code=error_code,
            idempotency_key_hash=entry.idempotency_key_hash,
        )

    def recent(self, limit: int = 50) -> list[AuditEntry]:
        with self._lock:
            return self._recent_locked(limit)

    def _recent_locked(self, limit: int = 50) -> list[AuditEntry]:
        limit = max(1, min(limit, 200))
        entries = sorted(self._entries.values(), key=lambda e: e.id, reverse=True)
        return entries[:limit]


class SqliteAuditLog:
    def __init__(self, path: Path | str) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS core_audit_log (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  created_at TEXT NOT NULL,
                  client_id TEXT NOT NULL,
                  seat_id TEXT NOT NULL,
                  role TEXT NOT NULL,
                  transport TEXT NOT NULL,
                  action TEXT NOT NULL,
                  args_json TEXT NOT NULL,
                  status TEXT NOT NULL,
                  result_ref TEXT,
                  error_code TEXT,
                  idempotency_key_hash TEXT
                );
                CREATE INDEX IF NOT EXISTS core_audit_log_created_at
                  ON core_audit_log(created_at DESC);
                CREATE INDEX IF NOT EXISTS core_audit_log_client_id
                  ON core_audit_log(client_id, created_at DESC);
                """
            )

    def start(
        self,
        actor: Actor,
        *,
        action: str,
        args: Mapping[str, object] | None = None,
        idempotency_key: str | None = None,
    ) -> int:
        with self._lock:
            return self._start_locked(
                actor,
                action=action,
                args=args,
                idempotency_key=idempotency_key,
            )

    def _start_locked(
        self,
        actor: Actor,
        *,
        action: str,
        args: Mapping[str, object] | None = None,
        idempotency_key: str | None = None,
    ) -> int:
        if not action or not action.strip():
            raise ValueError("action não pode ser vazia")
        created_at = datetime.now(timezone.utc).isoformat()
        entry = AuditEntry(
            id=0,
            created_at=created_at,
            client_id=actor.client_id,
            seat_id=actor.seat_id,
            role=actor.role,
            transport=actor.transport,
            action=action.strip(),
            args_json=_args_json(args),
            status="started",
            result_ref=None,
            error_code=None,
            idempotency_key_hash=_hash_key(idempotency_key),
        )
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                """
                INSERT INTO core_audit_log
                  (created_at, client_id, seat_id, role, transport, action,
                   args_json, status, result_ref, error_code,
                   idempotency_key_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.created_at,
                    entry.client_id,
                    entry.seat_id,
                    entry.role,
                    entry.transport,
                    entry.action,
                    entry.args_json,
                    entry.status,
                    entry.result_ref,
                    entry.error_code,
                    entry.idempotency_key_hash,
                ),
            )
            entry_id = cur.lastrowid
        return entry_id  # type: ignore[return-value]

    def finish(
        self,
        entry_id: int,
        *,
        status: str,
        result_ref: str | None = None,
        error_code: str | None = None,
    ) -> None:
        with self._lock:
            self._finish_locked(
                entry_id, status=status, result_ref=result_ref, error_code=error_code
            )

    def _finish_locked(
        self,
        entry_id: int,
        *,
        status: str,
        result_ref: str | None = None,
        error_code: str | None = None,
    ) -> None:
        if status not in ("ok", "error", "replayed"):
            raise ValueError("status deve ser ok, error ou replayed")
        with closing(self._connect()) as conn, conn:
            row = conn.execute(
                "SELECT id FROM core_audit_log WHERE id = ?", (entry_id,)
            ).fetchone()
            if row is None:
                raise ValueError(f"entrada {entry_id} não encontrada")
            conn.execute(
                """
                UPDATE core_audit_log
                SET status = ?, result_ref = ?, error_code = ?
                WHERE id = ?
                """,
                (status, result_ref, error_code, entry_id),
            )

    def recent(self, limit: int = 50) -> list[AuditEntry]:
        with self._lock:
            return self._recent_locked(limit)

    def _recent_locked(self, limit: int = 50) -> list[AuditEntry]:
        limit = max(1, min(limit, 200))
        with closing(self._connect()) as conn, conn:
            rows = conn.execute(
                """
                SELECT id, created_at, client_id, seat_id, role, transport,
                       action, args_json, status, result_ref, error_code,
                       idempotency_key_hash
                FROM core_audit_log
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            AuditEntry(
                id=row["id"],
                created_at=row["created_at"],
                client_id=row["client_id"],
                seat_id=row["seat_id"],
                role=row["role"],
                transport=row["transport"],
                action=row["action"],
                args_json=row["args_json"],
                status=row["status"],
                result_ref=row["result_ref"],
                error_code=row["error_code"],
                idempotency_key_hash=row["idempotency_key_hash"],
            )
            for row in rows
        ]


def make_audit_log(database_url: str) -> AuditLog:
    if database_url.startswith("sqlite:///"):
        raw = database_url[len("sqlite:///") :]
        path = Path(raw)
        if not path.is_absolute():
            path = BACKEND_ROOT / path
        return SqliteAuditLog(path)
    return MemoryAuditLog()
