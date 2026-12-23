"""Testes do gateway de dados (S08)."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from app.core.actors import Actor, ActionError, mcp_actor
from app.core.audit import AuditLog, MemoryAuditLog
from app.modules.dice.gateway import DiceGateway
from app.modules.dice.models import DiceError, DiceErrorCode, RollEnvelope


class FakeEnvelope:
    def __init__(
        self,
        id: int,
        author: str,
        visibility: str,
        formula: str = "1d20",
        **kwargs,
    ) -> None:
        self.id = id
        self.author = author
        self.visibility = visibility
        self.formula = formula
        self._extra = kwargs

    def model_dump(self, mode: str = "json") -> dict[str, Any]:
        return {
            "id": self.id,
            "created_at": datetime.now().isoformat(),
            "author": self.author,
            "visibility": self.visibility,
            "formula": self.formula,
            "counters": {"total": 10},
            "outcomes": {},
            "summary": f"{self.formula} → 10",
            "dice": [],
            "seed": "",
            "generator": "test",
            "library_version": "1.0",
            "packs": {},
            "record": {},
            **self._extra,
        }


class FakeService:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []
        self.error: DiceError | None = None

    async def roll(self, formula: str, *, author: str, visibility: str) -> RollEnvelope:
        self.calls.append((formula, author, visibility))
        if self.error:
            raise self.error
        return FakeEnvelope(id=7, author=author, visibility=visibility, formula=formula)


class FakeLimiter:
    def __init__(self, capacity: int = 2, window_seconds: float = 10.0) -> None:
        self.capacity = capacity
        self.window_seconds = window_seconds
        self.allowed_keys: list[str] = []
        self._allow = True

    def allow(self, key: str) -> bool:
        self.allowed_keys.append(key)
        return self._allow


class FakeHub:
    def __init__(self) -> None:
        self.calls: list[tuple[dict[str, Any], set[str] | None]] = []

    async def broadcast(self, message: dict[str, Any], *, roles: set[str] | None = None) -> None:
        self.calls.append((message, roles))


class BrokenAuditLog(AuditLog):
    def start(self, actor: Actor, *, action: str, args: dict[str, Any] | None = None, idempotency_key: str | None = None) -> int:
        raise RuntimeError("audit broken")

    def finish(self, entry_id: int, *, status: str, result_ref: str | None = None, error_code: str | None = None) -> None:
        pass

    def recent(self, limit: int = 50) -> list:
        return []


def run_async(coro):
    return asyncio.run(coro)


def test_public_roll_by_gm():
    gm = mcp_actor("gm-agent", "gm", "gm")
    player = mcp_actor("alaric-agent", "alaric", "player")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit)

    envelope = run_async(gateway.roll(gm, formula="2d6+3", visibility="public"))

    assert isinstance(envelope, FakeEnvelope)
    assert envelope.id == 7
    assert envelope.author == "gm-agent"
    assert envelope.visibility == "public"

    assert service.calls == [("2d6+3", "gm-agent", "public")]
    assert limiter.allowed_keys == ["mcp:gm-agent"]
    assert len(hub.calls) == 1
    msg, roles = hub.calls[0]
    assert roles is None
    assert msg["type"] == "dice.result"
    assert msg["author"] == "gm-agent"
    assert msg["visibility"] == "public"

    recent = audit.recent(1)
    assert len(recent) == 1
    entry = recent[0]
    assert entry.status == "ok"
    assert entry.action == "dice_roll"
    assert entry.result_ref == "roll:7"


def test_gm_only_roll_by_gm():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit)

    envelope = run_async(gateway.roll(gm, formula="1d20", visibility="gm_only"))

    assert envelope.visibility == "gm_only"
    assert len(hub.calls) == 1
    msg, roles = hub.calls[0]
    assert roles == {"gm"}

    recent = audit.recent(1)
    assert recent[0].status == "ok"


def test_player_attempts_gm_only():
    player = mcp_actor("alaric-agent", "alaric", "player")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit)

    try:
        run_async(gateway.roll(player, formula="1d20", visibility="gm_only"))
        assert False, "esperava ActionError"
    except ActionError as exc:
        assert exc.code == "forbidden"
        assert exc.status_code == 403

    assert limiter.allowed_keys == []
    assert service.calls == []
    assert hub.calls == []

    recent = audit.recent(1)
    assert recent[0].status == "error"
    assert recent[0].error_code == "forbidden"


def test_rate_limit_exceeded():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter()
    limiter._allow = False
    hub = FakeHub()
    audit = MemoryAuditLog()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit)

    try:
        run_async(gateway.roll(gm, formula="1d20", visibility="public"))
        assert False, "esperava ActionError"
    except ActionError as exc:
        assert exc.code == "rate_limited"
        assert exc.status_code == 429
        assert "2 a cada 10s" in exc.message

    assert service.calls == []
    assert hub.calls == []

    recent = audit.recent(1)
    assert recent[0].status == "error"
    assert recent[0].error_code == "rate_limited"


def test_dice_error_from_service():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    service.error = DiceError(DiceErrorCode.INVALID_VISIBILITY, "formula invalida")
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit)

    try:
        run_async(gateway.roll(gm, formula="1d20", visibility="public"))
        assert False, "esperava DiceError"
    except DiceError as exc:
        assert exc.code == DiceErrorCode.INVALID_VISIBILITY

    assert hub.calls == []

    recent = audit.recent(1)
    assert recent[0].status == "error"
    assert recent[0].error_code == DiceErrorCode.INVALID_VISIBILITY.value


def test_audit_start_failure():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = BrokenAuditLog()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit)

    try:
        run_async(gateway.roll(gm, formula="1d20", visibility="public"))
        assert False, "esperava RuntimeError"
    except RuntimeError:
        pass

    assert limiter.allowed_keys == []
    assert service.calls == []
    assert hub.calls == []


def test_invalid_visibility():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit)

    try:
        run_async(gateway.roll(gm, formula="1d20", visibility="secreta"))
        assert False, "esperava ActionError"
    except ActionError as exc:
        assert exc.code == "invalid_visibility"
        assert exc.status_code == 400

    assert limiter.allowed_keys == []
    assert service.calls == []
    assert hub.calls == []

    recent = audit.recent(1)
    assert recent[0].status == "error"
    assert recent[0].error_code == "invalid_visibility"


def test_broadcast_payload_exact():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit)

    run_async(
        gateway.roll(gm, formula="2d6+3", visibility="public", request_id="req-1")
    )

    assert len(hub.calls) == 1
    msg, roles = hub.calls[0]
    assert msg["type"] == "dice.result"
    assert msg["request_id"] == "req-1"
    assert msg["author"] == "gm-agent"
    assert msg["visibility"] == "public"
    assert msg["roll"]["id"] == 7
    assert msg["roll"]["author"] == "gm-agent"
    assert msg["roll"]["visibility"] == "public"
    assert msg["roll"]["formula"] == "2d6+3"

    assert service.calls == [("2d6+3", "gm-agent", "public")]