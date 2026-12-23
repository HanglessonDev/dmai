"""Papéis da mesa (GM x jogador) - camada de core reutilizável por módulos.

Os módulos não devem inventar o próprio segredo de GM. Aqui fica um único
mecanismo, persistido no banco local:

- senha do mestre definida uma vez pela UI, no computador do servidor (localhost);
- cookie HttpOnly assinado (HMAC) emitido no login;
- `request_is_gm()` para rotas REST e `Hub.role_of()` para conexões WebSocket.

Hoje existem dois papéis (`player` e `gm`). Módulos futuros (chat sussurrado,
fog of war, etc.) podem usar o mesmo papel sem acoplar ao módulo dice.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Protocol

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel

from app.config import BACKEND_ROOT

ROLE_PLAYER = "player"
ROLE_GM = "gm"
AUTH_COOKIE = "vtt_gm_session"
COOKIE_MAX_AGE = 60 * 60 * 24 * 30  # 30 dias

_PBKDF2_ITERATIONS = 200_000
_PASSWORD_MIN = 4
_PASSWORD_MAX = 200
_LOCAL_CLIENT_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}
_LOCAL_HOSTNAMES = {"127.0.0.1", "::1", "localhost", "testserver"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS core_auth (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""


class AuthError(Exception):
    def __init__(self, code: str, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code

    def to_payload(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


class _AuthStore(Protocol):
    def get(self, key: str) -> str | None: ...

    def set_many(self, values: dict[str, str]) -> None: ...


def _sqlite_path(database_url: str) -> Path | None:
    prefix = "sqlite:///"
    if not database_url.startswith(prefix):
        return None
    raw = database_url[len(prefix) :]
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = (BACKEND_ROOT / path).resolve()
    return path


class _SqliteAuthStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.executescript(_SCHEMA)

    def get(self, key: str) -> str | None:
        with sqlite3.connect(self.path) as connection:
            row = connection.execute(
                "SELECT value FROM core_auth WHERE key = ?", (key,)
            ).fetchone()
        return None if row is None else str(row[0])

    def set_many(self, values: dict[str, str]) -> None:
        with sqlite3.connect(self.path) as connection:
            connection.executemany(
                "INSERT INTO core_auth (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                list(values.items()),
            )
            connection.commit()


class _MemoryAuthStore:
    def __init__(self) -> None:
        self._values: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self._values.get(key)

    def set_many(self, values: dict[str, str]) -> None:
        self._values.update(values)


def _hash_password(password: str, *, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS
    )
    encoded_salt = base64.b64encode(salt).decode("ascii")
    encoded_digest = base64.b64encode(digest).decode("ascii")
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${encoded_salt}${encoded_digest}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, encoded_salt, encoded_digest = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(encoded_salt)
        expected = base64.b64decode(encoded_digest)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, int(iterations)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def _make_token(secret: str, *, issued_at: int | None = None) -> str:
    issued = int(time.time()) if issued_at is None else issued_at
    nonce = secrets.token_urlsafe(16)
    payload = f"v1.{issued}.{nonce}"
    signature = hmac.new(
        secret.encode("ascii"), payload.encode("ascii"), hashlib.sha256
    ).hexdigest()
    return f"{payload}.{signature}"


def is_local_request(request: Request) -> bool:
    """Só o computador do servidor pode definir a senha inicial do mestre.

    Também exige que o Host seja local: um túnel (cloudflared) chega ao
    backend por 127.0.0.1, mas preserva o hostname público no header Host.
    """
    client_host = (request.client.host if request.client else "").lower()
    hostname = (request.url.hostname or "").lower()
    return client_host in _LOCAL_CLIENT_HOSTS and hostname in _LOCAL_HOSTNAMES


class AuthService:
    def __init__(self, database_url: str) -> None:
        path = _sqlite_path(database_url)
        self._store: _AuthStore = (
            _SqliteAuthStore(path) if path is not None else _MemoryAuthStore()
        )
        self._lock = threading.Lock()

    @property
    def configured(self) -> bool:
        return self._store.get("password_hash") is not None

    def setup(self, password: str, *, local: bool) -> str:
        """Define a senha do mestre (uma vez, via localhost) e devolve o token."""
        with self._lock:
            if self.configured:
                raise AuthError(
                    "already_configured",
                    "a senha do mestre já foi definida",
                    status_code=409,
                )
            if not local:
                raise AuthError(
                    "forbidden",
                    "defina a senha do mestre no computador onde o servidor roda",
                    status_code=403,
                )
            self._validate_password(password)
            secret = secrets.token_hex(32)
            self._store.set_many(
                {
                    "password_hash": _hash_password(password),
                    "token_secret": secret,
                }
            )
        return _make_token(secret)

    def login(self, password: str) -> str:
        stored = self._store.get("password_hash")
        if stored is None:
            raise AuthError(
                "not_configured",
                "a senha do mestre ainda não foi definida",
                status_code=409,
            )
        if not isinstance(password, str) or not _verify_password(password, stored):
            raise AuthError("invalid_password", "senha incorreta", status_code=401)
        secret = self._store.get("token_secret")
        if secret is None:
            raise AuthError("not_configured", "autenticação indisponível", status_code=409)
        return _make_token(secret)

    def is_gm_token(self, token: str | None) -> bool:
        if not token:
            return False
        secret = self._store.get("token_secret")
        if secret is None:
            return False
        try:
            version, issued_raw, nonce, signature = token.split(".", 3)
            issued = int(issued_raw)
        except (ValueError, AttributeError):
            return False
        if version != "v1" or not nonce:
            return False
        age = int(time.time()) - issued
        if age < -300 or age > COOKIE_MAX_AGE:
            return False
        payload = f"v1.{issued}.{nonce}"
        expected = hmac.new(
            secret.encode("ascii"), payload.encode("ascii"), hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(signature, expected)
    def revoke(self, token: str | None) -> bool:
        """Invalida sessões GM emitidas (logout de verdade, não só cookie)."""
        if not self.is_gm_token(token):
            return False
        with self._lock:
            self._store.set_many({"token_secret": secrets.token_hex(32)})
        return True

    @staticmethod
    def _validate_password(password: str) -> None:
        if not isinstance(password, str):
            raise AuthError("invalid_password", "senha inválida")
        if len(password) < _PASSWORD_MIN:
            raise AuthError(
                "invalid_password",
                f"a senha precisa ter pelo menos {_PASSWORD_MIN} caracteres",
            )
        if len(password) > _PASSWORD_MAX:
            raise AuthError(
                "invalid_password",
                f"a senha pode ter no máximo {_PASSWORD_MAX} caracteres",
            )


def request_is_gm(request: Request) -> bool:
    """Papel da requisição REST atual a partir do cookie assinado."""
    auth = getattr(request.app.state, "auth", None)
    if auth is None:
        return False
    return bool(auth.is_gm_token(request.cookies.get(AUTH_COOKIE)))


class _PasswordBody(BaseModel):
    password: str = ""


def _session_payload(
    request: Request, auth: AuthService, *, role: str | None = None
) -> dict[str, object]:
    configured = auth.configured
    if role is None:
        role = (
            ROLE_GM
            if auth.is_gm_token(request.cookies.get(AUTH_COOKIE))
            else ROLE_PLAYER
        )
    return {
        "role": role,
        "gm_configured": configured,
        "setup_allowed": (not configured) and is_local_request(request),
    }


def _set_gm_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        key=AUTH_COOKIE,
        value=token,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/",
    )


def register_auth_routes(app: FastAPI, auth: AuthService) -> None:
    @app.get("/api/auth/session", tags=["core"])
    def session(request: Request) -> dict[str, object]:
        return _session_payload(request, auth)

    @app.post("/api/auth/gm/setup", tags=["core"])
    def setup_gm(payload: _PasswordBody, request: Request, response: Response) -> dict[str, object]:
        try:
            token = auth.setup(payload.password, local=is_local_request(request))
        except AuthError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.to_payload()) from exc
        _set_gm_cookie(response, request, token)
        return _session_payload(request, auth, role=ROLE_GM)

    @app.post("/api/auth/gm/login", tags=["core"])
    def login_gm(payload: _PasswordBody, request: Request, response: Response) -> dict[str, object]:
        try:
            token = auth.login(payload.password)
        except AuthError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.to_payload()) from exc
        _set_gm_cookie(response, request, token)
        return _session_payload(request, auth, role=ROLE_GM)

    @app.post("/api/auth/gm/logout", tags=["core"])
    def logout_gm(request: Request, response: Response) -> dict[str, object]:
        # Revoga no servidor: cookie copiado não continua valendo depois
        # do logout. Só revoga quem apresentou token GM válido.
        auth.revoke(request.cookies.get(AUTH_COOKIE))
        response.delete_cookie(key=AUTH_COOKIE, path="/")
        return _session_payload(request, auth, role=ROLE_PLAYER)
