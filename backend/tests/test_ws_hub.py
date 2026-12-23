"""Hub WS: limite, papéis, cliente morto/lento e broadcast concorrente."""
import asyncio
import pytest
from app.ws import Hub

class FakeSocket:
    def __init__(self, *, fail=False, delay=0.0):
        self.fail = fail
        self.delay = delay
        self.accepted = False
        self.closed_code = None
        self.sent = []
    async def accept(self):
        self.accepted = True
    async def close(self, code=1000):
        self.closed_code = code
    async def send_text(self, data):
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.fail:
            raise RuntimeError("socket morto")
        self.sent.append(data)

def test_broadcast_filters_roles_exclude_and_drops_dead():
    async def scenario():
        hub = Hub()
        gm, player, dead = FakeSocket(), FakeSocket(), FakeSocket(fail=True)
        assert await hub.connect(gm, role="gm")
        assert await hub.connect(player, role="player")
        assert await hub.connect(dead, role="gm")
        await hub.broadcast({"type": "privado"}, roles={"gm"})
        assert len(gm.sent) == 1
        assert player.sent == []
        assert hub.count == 2  # morto removido
        await hub.broadcast({"type": "eco"}, exclude=gm)
        assert len(gm.sent) == 1
        assert len(player.sent) == 1
    asyncio.run(scenario())

def test_connect_reserves_slot_before_accept():
    async def scenario():
        hub = Hub(max_connections=1)
        first, second = FakeSocket(), FakeSocket()
        results = await asyncio.gather(hub.connect(first), hub.connect(second))
        assert sorted(results) == [False, True]
        assert hub.count == 1
    asyncio.run(scenario())

def test_slow_client_does_not_block_broadcast():
    async def scenario():
        hub = Hub(send_timeout=0.01)
        slow, fast = FakeSocket(delay=1.0), FakeSocket()
        await hub.connect(slow)
        await hub.connect(fast)
        await hub.broadcast({"type": "chat", "text": "oi"})
        assert len(fast.sent) == 1
        assert hub.count == 1  # lento caiu por timeout
    asyncio.run(scenario())

def test_unknown_role_is_rejected():
    async def scenario():
        hub = Hub()
        with pytest.raises(ValueError):
            await hub.connect(FakeSocket(), role="admin")  # type: ignore[arg-type]
    asyncio.run(scenario())
