"""Testes do gateway de dados (S08 + S09)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from app.core.actors import Actor, ActionError, mcp_actor
from app.core.audit import AuditLog, MemoryAuditLog
from app.core.idempotency import MemoryIdempotencyStore
from app.modules.dice.gateway import DiceGateway
from app.modules.dice.models import DiceError, DiceErrorCode, RollEnvelope, DieView


class FakeService:
    def __init__(self, delay: float = 0.0) -> None:
        self.calls: list[tuple[str, str, str]] = []
        self.error: DiceError | None = None
        self._delay = delay

    async def roll(self, formula: str, *, author: str, visibility: str) -> RollEnvelope:
        self.calls.append((formula, author, visibility))
        if self._delay:
            await asyncio.sleep(self._delay)
        if self.error:
            raise self.error
        return RollEnvelope(
            id=7,
            created_at=datetime.now(timezone.utc),
            author=author,
            visibility=visibility,
            formula=formula,
            counters={"total": 10},
            outcomes={},
            summary=f"{formula} → 10",
            dice=[],
            seed="",
            generator="test",
            library_version="1.0",
            packs={},
            record={},
        )


class FakeLimiter:
    def __init__(
        self,
        capacity: int = 2,
        window_seconds: float = 10.0,
        sequence: list[bool] | None = None,
    ) -> None:
        self.capacity = capacity
        self.window_seconds = window_seconds
        self.allowed_keys: list[str] = []
        self._sequence = sequence
        self._idx = 0
        self._allow = True

    def allow(self, key: str) -> bool:
        self.allowed_keys.append(key)
        if self._sequence is not None:
            if self._idx < len(self._sequence):
                result = self._sequence[self._idx]
                self._idx += 1
                return result
            return self._sequence[-1]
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


def _make_gateway(service=None, limiter=None, hub=None, audit=None, idempotency=None):
    return DiceGateway(
        service or FakeService(),
        limiter=limiter or FakeLimiter(),
        hub=hub or FakeHub(),
        audit_log=audit or MemoryAuditLog(),
        idempotency=idempotency or MemoryIdempotencyStore(),
    )


def test_public_roll_by_gm():
    gm = mcp_actor("gm-agent", "gm", "gm")
    player = mcp_actor("alaric-agent", "alaric", "player")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

    envelope = run_async(gateway.roll(gm, formula="2d6+3", visibility="public"))

    assert isinstance(envelope, RollEnvelope)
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
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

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
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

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
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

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
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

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
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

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
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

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
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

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


# --- S09: idempotência ---

def test_idempotency_retry_same_key_same_args():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

    env1 = run_async(gateway.roll(gm, formula="2d6+3", visibility="public", idempotency_key="roll-1"))
    env2 = run_async(gateway.roll(gm, formula="2d6+3", visibility="public", idempotency_key="roll-1"))

    assert env1.id == env2.id == 7
    assert len(service.calls) == 1
    assert len(limiter.allowed_keys) == 1
    assert len(hub.calls) == 1

    recent = audit.recent(2)
    statuses = [e.status for e in recent]
    assert "ok" in statuses
    assert "replayed" in statuses
    assert all(e.result_ref == "roll:7" for e in recent)


def test_idempotency_conflict_different_formula():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

    run_async(gateway.roll(gm, formula="2d6+3", visibility="public", idempotency_key="roll-1"))

    try:
        run_async(gateway.roll(gm, formula="1d20", visibility="public", idempotency_key="roll-1"))
        assert False, "esperava ActionError idempotency_conflict"
    except ActionError as exc:
        assert exc.code == "idempotency_conflict"
        assert exc.status_code == 409

    assert len(service.calls) == 1
    assert len(limiter.allowed_keys) == 1
    assert len(hub.calls) == 1

    recent = audit.recent(2)
    statuses = [e.status for e in recent]
    assert "ok" in statuses
    assert "error" in statuses
    assert any(e.error_code == "idempotency_conflict" for e in recent)


def test_idempotency_conflict_different_visibility():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

    run_async(gateway.roll(gm, formula="1d20", visibility="public", idempotency_key="roll-1"))

    try:
        run_async(gateway.roll(gm, formula="1d20", visibility="gm_only", idempotency_key="roll-1"))
        assert False, "esperava ActionError idempotency_conflict"
    except ActionError as exc:
        assert exc.code == "idempotency_conflict"
        assert exc.status_code == 409

    assert len(service.calls) == 1
    assert len(hub.calls) == 1


def test_idempotency_replay_does_not_consume_rate_limit():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter(sequence=[True, False])
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

    run_async(gateway.roll(gm, formula="1d20", visibility="public", idempotency_key="roll-1"))
    run_async(gateway.roll(gm, formula="1d20", visibility="public", idempotency_key="roll-1"))

    assert len(limiter.allowed_keys) == 1
    assert len(service.calls) == 1
    assert len(hub.calls) == 1


def test_idempotency_blank_key_no_op():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

    run_async(gateway.roll(gm, formula="1d20", visibility="public", idempotency_key="   "))
    run_async(gateway.roll(gm, formula="1d20", visibility="public", idempotency_key="   "))

    assert len(service.calls) == 2
    assert len(hub.calls) == 2

    recent = audit.recent(2)
    assert all(e.status == "ok" for e in recent)
    assert not any(e.status == "replayed" for e in recent)


def test_idempotency_invalid_long_key():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

    long_key = "x" * 129
    try:
        run_async(gateway.roll(gm, formula="1d20", visibility="public", idempotency_key=long_key))
        assert False, "esperava ActionError invalid_idempotency_key"
    except ActionError as exc:
        assert exc.code == "invalid_idempotency_key"
        assert exc.status_code == 400

    assert limiter.allowed_keys == []
    assert service.calls == []
    assert hub.calls == []

    recent = audit.recent(1)
    assert recent[0].status == "error"
    assert recent[0].error_code == "invalid_idempotency_key"
    # hash gravado tem 64 chars e difere da chave pura
    entry = recent[0]
    # idempotency_key_hash é acessível via recent
    # o hash do idempotency_key longo tem 64 chars (sha256)
    assert entry.idempotency_key_hash is not None
    assert len(entry.idempotency_key_hash) == 64
    assert entry.idempotency_key_hash != long_key


def test_idempotency_different_client_no_replay():
    gm1 = mcp_actor("gm-agent", "gm", "gm")
    gm2 = mcp_actor("gm-agent-2", "gm", "gm")

    service = FakeService()
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

    run_async(gateway.roll(gm1, formula="1d20", visibility="public", idempotency_key="roll-1"))
    run_async(gateway.roll(gm2, formula="1d20", visibility="public", idempotency_key="roll-1"))

    assert len(service.calls) == 2
    assert len(hub.calls) == 2

    recent = audit.recent(2)
    assert all(e.status == "ok" for e in recent)
    assert not any(e.status == "replayed" for e in recent)


def test_idempotency_concurrency_same_key():
    gm = mcp_actor("gm-agent", "gm", "gm")

    service = FakeService(delay=0.01)
    limiter = FakeLimiter()
    hub = FakeHub()
    audit = MemoryAuditLog()
    idempotency = MemoryIdempotencyStore()

    gateway = DiceGateway(service, limiter=limiter, hub=hub, audit_log=audit, idempotency=idempotency)

    async def run_both():
        return await asyncio.gather(
            gateway.roll(gm, formula="1d20", visibility="public", idempotency_key="roll-1"),
            gateway.roll(gm, formula="1d20", visibility="public", idempotency_key="roll-1"),
        )

    env1, env2 = run_async(run_both())

    assert env1.id == env2.id == 7
    assert len(service.calls) == 1
    assert len(hub.calls) == 1

    recent = audit.recent(2)
    statuses = [e.status for e in recent]
    assert "ok" in statuses
    assert "replayed" in statuses