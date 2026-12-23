"""Testes de auditoria persistente em core (spec 0003, S05)."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.core.audit import MemoryAuditLog, SqliteAuditLog, make_audit_log
from app.core.actors import mcp_actor


def _actor():
    return mcp_actor("gm-agent", "gm", "gm")


def test_memory_start_cria_entrada_started():
    log = MemoryAuditLog()
    entry_id = log.start(_actor(), action="dice_roll", args={"formula": "2d6"})
    entry = log.recent(1)[0]
    assert entry_id == entry.id == 1
    assert entry.status == "started"
    assert entry.client_id == "gm-agent"
    assert entry.seat_id == "gm"
    assert entry.role == "gm"
    assert entry.transport == "mcp"
    assert entry.action == "dice_roll"
    assert entry.args_json == '{"formula":"2d6"}'
    assert entry.result_ref is None
    assert entry.error_code is None
    assert entry.idempotency_key_hash is None


def test_memory_finish_ok_grava_status_ok_e_result_ref():
    log = MemoryAuditLog()
    entry_id = log.start(_actor(), action="dice_roll")
    log.finish(entry_id, status="ok", result_ref="roll:7")
    entry = log.recent(1)[0]
    assert entry.status == "ok"
    assert entry.result_ref == "roll:7"
    assert entry.error_code is None


def test_memory_finish_error_grava_status_error_e_error_code():
    log = MemoryAuditLog()
    entry_id = log.start(_actor(), action="dice_roll")
    log.finish(entry_id, status="error", error_code="forbidden")
    entry = log.recent(1)[0]
    assert entry.status == "error"
    assert entry.error_code == "forbidden"
    assert entry.result_ref is None


def test_memory_finish_replayed_grava_status_replayed():
    log = MemoryAuditLog()
    entry_id = log.start(_actor(), action="initiative_next")
    log.finish(entry_id, status="replayed", result_ref="turn:2")
    entry = log.recent(1)[0]
    assert entry.status == "replayed"
    assert entry.result_ref == "turn:2"


def test_memory_finish_status_invalido_levanta_value_error():
    log = MemoryAuditLog()
    entry_id = log.start(_actor(), action="dice_roll")
    with pytest.raises(ValueError):
        log.finish(entry_id, status="invalido")


def test_memory_finish_id_inexistente_levanta_value_error():
    log = MemoryAuditLog()
    with pytest.raises(ValueError):
        log.finish(999, status="ok")


def test_args_nao_vazam_token_autorizacao_e_password_aninhado():
    log = MemoryAuditLog()
    args = {
        "formula": "2d6",
        "token": "segredo-puro",
        "Authorization": "Bearer xyz",
        "meta": {"password": "senha-interna", "nested": {"seed": "semente"}},
    }
    log.start(_actor(), action="dice_roll", args=args)
    entry = log.recent(1)[0]
    payload = json.loads(entry.args_json)
    assert "token" not in payload
    assert "authorization" not in payload
    assert payload["meta"]["nested"] == {}
    assert "segredo-puro" not in entry.args_json
    assert "senha-interna" not in entry.args_json
    assert "Bearer xyz" not in entry.args_json


def test_idempotency_key_grava_somente_hash():
    log = MemoryAuditLog()
    chave = "minha-chave-de-idempotencia"
    entry_id = log.start(
        _actor(), action="dice_roll", idempotency_key=chave
    )
    entry = log.recent(1)[0]
    import hashlib

    esperado = hashlib.sha256(chave.encode("utf-8")).hexdigest()
    assert entry.idempotency_key_hash == esperado
    assert chave not in entry.args_json


def test_string_longa_em_args_truncada_em_200_e_chaves_ordenadas():
    log = MemoryAuditLog()
    args = {
        "zebra": "x" * 300,
        "alpha": {"b": 1, "a": 2},
        "longo": "y" * 250,
    }
    log.start(_actor(), action="dice_roll", args=args)
    entry = log.recent(1)[0]
    payload = json.loads(entry.args_json)
    assert list(payload.keys()) == ["alpha", "longo", "zebra"]
    assert payload["zebra"] == "x" * 200
    assert payload["longo"] == "y" * 200
    assert payload["alpha"] == {"a": 2, "b": 1}


def test_recent_retorna_id_decrescente_e_respeita_limit():
    log = MemoryAuditLog()
    ids = [log.start(_actor(), action=f"acao-{i}") for i in range(5)]
    recentes = log.recent(3)
    assert [e.id for e in recentes] == [ids[-1], ids[-2], ids[-3]]
    todos = log.recent(200)
    assert [e.id for e in todos] == sorted(ids, reverse=True)


def test_sqlite_audit_log_persiste_entre_instancias(tmp_path):
    arquivo = tmp_path / "audit.db"
    log1 = SqliteAuditLog(arquivo)
    entry_id = log1.start(_actor(), action="dice_roll", args={"formula": "1d4"})
    log1.finish(entry_id, status="ok", result_ref="roll:3")

    log2 = SqliteAuditLog(arquivo)
    entradas = log2.recent(10)
    assert len(entradas) == 1
    assert entradas[0].id == entry_id
    assert entradas[0].action == "dice_roll"
    assert entradas[0].status == "ok"
    assert entradas[0].result_ref == "roll:3"


def test_make_audit_log_sqlite_retorna_sqlite_e_nao_sqlite_retorna_memory(tmp_path):
    assert isinstance(make_audit_log("postgres://localhost/vtt"), MemoryAuditLog)
    assert isinstance(make_audit_log(""), MemoryAuditLog)
    assert isinstance(
        make_audit_log(f"sqlite:///{(tmp_path / 'audit.db').as_posix()}"),
        SqliteAuditLog,
    )


def test_memory_audit_log_concurrent_starts_have_unique_ids():
    log = MemoryAuditLog()

    def start_one(_i):
        return log.start(_actor(), action="dice_roll")

    with ThreadPoolExecutor(max_workers=8) as executor:
        ids = list(executor.map(start_one, range(40)))
    assert len(set(ids)) == 40
    assert len(log.recent(50)) == 40


def test_audit_args_sanitize_token_inside_list():
    log = MemoryAuditLog()
    log.start(
        _actor(),
        action="dice_roll",
        args={"items": [{"token": "segredo-lista", "formula": "1d20"}]},
    )
    entry = log.recent(1)[0]
    assert "segredo-lista" not in entry.args_json
    assert "1d20" in entry.args_json


def test_audit_idempotency_key_hash_uses_stripped_key():
    log = MemoryAuditLog()
    log.start(_actor(), action="dice_roll", idempotency_key=" chave-1 ")
    entry = log.recent(1)[0]
    esperado = hashlib.sha256("chave-1".encode("utf-8")).hexdigest()
    assert entry.idempotency_key_hash == esperado
