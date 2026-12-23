"""Testes de idempotência persistente em core (spec 0003, S06)."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from app.core.idempotency import (
    IDEMPOTENCY_TTL,
    MemoryIdempotencyStore,
    SqliteIdempotencyStore,
    make_idempotency_store,
    normalize_idempotency_key,
    hash_idempotency_key,
    hash_request,
)
from app.core.actors import ActionError


class FakeClock:
    def __init__(self, start: datetime):
        self.current = start

    def __call__(self) -> datetime:
        return self.current


def test_normalize_idempotency_key_variantes():
    assert normalize_idempotency_key(None) is None
    assert normalize_idempotency_key("") is None
    assert normalize_idempotency_key("   ") is None
    assert normalize_idempotency_key("  chave-1  ") == "chave-1"


def test_normalize_idempotency_key_longa_levanta_actionerror():
    with pytest.raises(ActionError) as exc:
        normalize_idempotency_key("x" * 129)
    assert exc.value.code == "invalid_idempotency_key"
    assert exc.value.status_code == 400


def test_hashes_deterministicos_e_independentes_de_ordem():
    k1 = hash_idempotency_key("minha-chave")
    k2 = hash_idempotency_key("minha-chave")
    assert k1 == k2

    r1 = hash_request({"a": 1, "b": 2})
    r2 = hash_request({"b": 2, "a": 1})
    assert r1 == r2


def test_memory_lookup_sem_registro_retorna_none():
    store = MemoryIdempotencyStore()
    result = store.lookup(client_id="c1", action="dice_roll", key="chave-1")
    assert result is None


def test_memory_save_e_lookup_retornam_mesma_resposta():
    store = MemoryIdempotencyStore()
    response = {"total": 7, "rolls": [3, 4]}
    store.save(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
        response=response,
    )
    result = store.lookup(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
    )
    assert result == response
    # mutar o dict retornado não altera o próximo lookup
    result["total"] = 999
    result2 = store.lookup(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
    )
    assert result2["total"] == 7


def test_mesma_chave_args_diferentes_levanta_conflito():
    store = MemoryIdempotencyStore()
    store.save(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
        response={"total": 7},
    )
    with pytest.raises(ActionError) as exc:
        store.lookup(
            client_id="c1",
            action="dice_roll",
            key="chave-1",
            args={"formula": "3d6"},
        )
    assert exc.value.code == "idempotency_conflict"
    assert exc.value.status_code == 409
    assert exc.value.message == "chave de idempotência reutilizada com argumentos diferentes"


def test_isolamento_por_client_id():
    store = MemoryIdempotencyStore()
    store.save(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
        response={"total": 7},
    )
    # outro cliente não encontra
    result = store.lookup(
        client_id="c2",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
    )
    assert result is None
    # outro cliente não conflita
    store.save(
        client_id="c2",
        action="dice_roll",
        key="chave-1",
        args={"formula": "3d6"},
        response={"total": 10},
    )
    result = store.lookup(
        client_id="c2",
        action="dice_roll",
        key="chave-1",
        args={"formula": "3d6"},
    )
    assert result == {"total": 10}


def test_isolamento_por_action():
    store = MemoryIdempotencyStore()
    store.save(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
        response={"total": 7},
    )
    # outra action não encontra
    result = store.lookup(
        client_id="c1",
        action="initiative_next",
        key="chave-1",
        args={"formula": "2d6"},
    )
    assert result is None
    # outra action não conflita
    store.save(
        client_id="c1",
        action="initiative_next",
        key="chave-1",
        args={},
        response={"turn": 2},
    )
    result = store.lookup(
        client_id="c1",
        action="initiative_next",
        key="chave-1",
        args={},
    )
    assert result == {"turn": 2}


def test_registro_expirado_lookup_retorna_none():
    start = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    clock = FakeClock(start)
    store = MemoryIdempotencyStore(now=clock)
    store.save(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
        response={"total": 7},
    )
    # avança 24 horas + 1 segundo
    clock.current = start + IDEMPOTENCY_TTL + timedelta(seconds=1)
    result = store.lookup(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
    )
    assert result is None


def test_depois_de_expirar_save_com_args_diferentes_funciona():
    start = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    clock = FakeClock(start)
    store = MemoryIdempotencyStore(now=clock)
    store.save(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
        response={"total": 7},
    )
    clock.current = start + IDEMPOTENCY_TTL + timedelta(seconds=1)
    # depois de expirar, save com args diferentes deve funcionar
    store.save(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "3d6"},
        response={"total": 12},
    )
    result = store.lookup(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "3d6"},
    )
    assert result == {"total": 12}


def test_save_args_diferentes_antes_expirar_levanta_conflito_mantem_original():
    store = MemoryIdempotencyStore()
    store.save(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
        response={"total": 7},
    )
    with pytest.raises(ActionError) as exc:
        store.save(
            client_id="c1",
            action="dice_roll",
            key="chave-1",
            args={"formula": "3d6"},
            response={"total": 12},
        )
    assert exc.value.code == "idempotency_conflict"
    assert exc.value.status_code == 409
    # resposta original mantida
    result = store.lookup(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
    )
    assert result == {"total": 7}


def test_sqlite_persiste_entre_instancias_e_nao_grava_chave_pura(tmp_path):
    arquivo = tmp_path / "idempotency.db"
    store1 = SqliteIdempotencyStore(arquivo)
    store1.save(
        client_id="c1",
        action="dice_roll",
        key="minha-chave-secreta",
        args={"formula": "2d6"},
        response={"total": 7},
    )

    store2 = SqliteIdempotencyStore(arquivo)
    result = store2.lookup(
        client_id="c1",
        action="dice_roll",
        key="minha-chave-secreta",
        args={"formula": "2d6"},
    )
    assert result == {"total": 7}

    # chave pura não aparece nos bytes do arquivo
    content = arquivo.read_bytes()
    assert b"minha-chave-secreta" not in content


def test_sqlite_apaga_expirado_no_lookup_com_relogio_falso(tmp_path):
    arquivo = tmp_path / "idempotency.db"
    start = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    clock = FakeClock(start)

    store1 = SqliteIdempotencyStore(arquivo, now=clock)
    store1.save(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
        response={"total": 7},
    )

    clock.current = start + IDEMPOTENCY_TTL + timedelta(seconds=1)

    store2 = SqliteIdempotencyStore(arquivo, now=clock)
    result = store2.lookup(
        client_id="c1",
        action="dice_roll",
        key="chave-1",
        args={"formula": "2d6"},
    )
    assert result is None


def test_make_idempotency_store_sqlite_retorna_sqlite_e_nao_sqlite_retorna_memory(
    tmp_path,
):
    assert isinstance(make_idempotency_store("postgres://localhost/vtt"), MemoryIdempotencyStore)
    assert isinstance(make_idempotency_store(""), MemoryIdempotencyStore)
    assert isinstance(
        make_idempotency_store(f"sqlite:///{(tmp_path / 'idempotency.db').as_posix()}"),
        SqliteIdempotencyStore,
    )