import asyncio

from app.modules.dice.store import MemoryStore, SqliteStore, make_store


async def _add(store, **overrides):
    payload = dict(
        created_at="2026-12-21T12:00:00+00:00",
        author="Ana",
        visibility="public",
        formula="1d6",
        counters_json='{"total": 3}',
        summary="1d6 → 3",
        record_json='{"format": "astragal-record/1"}',
        library_version="0.1.0",
    )
    payload.update(overrides)
    return await store.add(**payload)


def test_sqlite_store_roundtrip_and_restart(tmp_path):
    path = tmp_path / "rolls.db"

    async def scenario():
        store = SqliteStore(path)
        first = await _add(store)
        second = await _add(store, author="Bia")

        listed = await store.list(limit=10, before_id=None)
        assert [row.id for row in listed] == [second, first]
        assert [row.author for row in listed] == ["Bia", "Ana"]

        older = await store.list(limit=1, before_id=second)
        assert [row.id for row in older] == [first]
        assert (await store.get(first)).formula == "1d6"

        await store.set_verified(first, True)
        reopened = SqliteStore(path)
        row = await reopened.get(first)
        assert row is not None and row.verified is True

    asyncio.run(scenario())


def test_memory_store_ring_buffer():
    async def scenario():
        store = MemoryStore(max_entries=2)
        ids = [await _add(store) for _ in range(3)]
        listed = await store.list(limit=10, before_id=None)
        assert [row.id for row in listed] == [ids[2], ids[1]]
        assert await store.get(ids[0]) is None
        assert await store.get(ids[1]) is not None
        await store.set_verified(ids[1], True)
        assert (await store.get(ids[1])).verified is True

    asyncio.run(scenario())


def test_make_store_falls_back_to_memory_for_non_sqlite():
    store = make_store("postgresql+psycopg://user@localhost/vtt")
    assert isinstance(store, MemoryStore)


def test_make_store_uses_sqlite(tmp_path):
    store = make_store(f"sqlite:///{tmp_path / 'vtt.db'}")
    assert isinstance(store, SqliteStore)
    assert (tmp_path / "vtt.db").exists()
