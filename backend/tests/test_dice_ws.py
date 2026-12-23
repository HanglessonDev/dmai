from fastapi.testclient import TestClient


def _connect(client):
    ws = client.websocket_connect("/ws")
    connection = ws.__enter__()
    assert connection.receive_json()["type"] == "welcome"
    return ws, connection


def test_two_clients_receive_the_same_record(make_dice_app):
    client = TestClient(make_dice_app())
    ws1_ctx, ws1 = _connect(client)
    ws2_ctx, ws2 = _connect(client)
    try:
        ws1.send_json(
            {
                "type": "dice.roll",
                "request_id": "c-1",
                "expr": "4d6kh3",
                "visibility": "public",
                "author": "Ana",
            }
        )

        first = ws1.receive_json()
        second = ws2.receive_json()

        assert first == second
        assert first["type"] == "dice.result"
        assert first["request_id"] == "c-1"
        assert first["author"] == "Ana"
        assert first["visibility"] == "public"

        roll = first["roll"]
        assert roll["author"] == "Ana"
        assert roll["formula"] == "4d6kh3"
        assert roll["record"]["format"] == "astragal-record/1"
        assert roll["record"]["seed"] == roll["seed"]
        assert roll["library_version"] == "0.1.0"
        assert len(roll["dice"]) == 4
        assert "total" in roll["counters"]

        # O record persistido é idêntico ao transmitido.
        persisted = client.get(f"/api/modules/dice/rolls/{roll['id']}").json()
        assert persisted == roll
    finally:
        ws1_ctx.__exit__(None, None, None)
        ws2_ctx.__exit__(None, None, None)


def test_invalid_formula_errors_only_to_requester_and_does_not_broadcast(make_dice_app):
    client = TestClient(make_dice_app())
    ws1_ctx, ws1 = _connect(client)
    ws2_ctx, ws2 = _connect(client)
    try:
        ws1.send_json({"type": "dice.roll", "request_id": "c-bad", "expr": "4d6kj3"})

        error = ws1.receive_json()
        assert error["type"] == "dice.error"
        assert error["request_id"] == "c-bad"
        assert error["code"] == "invalid_formula"
        assert error["position"] == 3
        assert "kj" in error["message"]

        # Nada foi persistido.
        assert client.get("/api/modules/dice/rolls").json() == []

        # O outro cliente não recebeu o erro; a próxima mensagem dele é o chat.
        ws1.send_json({"type": "chat", "text": "probe", "author": "Ana"})
        assert ws1.receive_json()["type"] == "chat"
        assert ws2.receive_json() == {"type": "chat", "text": "probe", "author": "Ana"}
    finally:
        ws1_ctx.__exit__(None, None, None)
        ws2_ctx.__exit__(None, None, None)


def test_ws_rate_limit_per_connection(make_dice_app):
    client = TestClient(make_dice_app(dice_rate_limit="2/10s"))
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "welcome"

        for index in range(2):
            ws.send_json({"type": "dice.roll", "request_id": f"c-{index}", "expr": "1d6"})
            assert ws.receive_json()["type"] == "dice.result"

        ws.send_json({"type": "dice.roll", "request_id": "c-2", "expr": "1d6"})
        limited = ws.receive_json()
        assert limited["type"] == "dice.error"
        assert limited["request_id"] == "c-2"
        assert limited["code"] == "rate_limited"

        assert len(client.get("/api/modules/dice/rolls").json()) == 2


def test_ws_rejects_gm_only_visibility(make_dice_app):
    client = TestClient(make_dice_app())
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "welcome"
        ws.send_json(
            {
                "type": "dice.roll",
                "request_id": "c-gm",
                "expr": "1d20",
                "visibility": "gm_only",
            }
        )
        error = ws.receive_json()
        assert error["type"] == "dice.error"
        assert error["code"] == "forbidden"
        assert error["request_id"] == "c-gm"


def test_ws_too_many_dice_and_expression_too_long(make_dice_app):
    client = TestClient(make_dice_app(dice_max_dice=5))
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "welcome"

        ws.send_json({"type": "dice.roll", "request_id": "c-many", "expr": "6d6"})
        error = ws.receive_json()
        assert error["code"] == "too_many_dice"
        assert error["request_id"] == "c-many"

        ws.send_json({"type": "dice.roll", "request_id": "c-long", "expr": "d" + "6" * 200})
        error = ws.receive_json()
        assert error["code"] == "expression_too_long"
        assert error["request_id"] == "c-long"


def test_rest_public_roll_broadcasts_to_ws(make_dice_app):
    """REST público faz broadcast: WS humano recebe dice.result com mesmo roll.id."""
    client = TestClient(make_dice_app())
    ws_ctx, ws = _connect(client)
    try:
        # POST público
        resp = client.post(
            "/api/modules/dice/roll",
            json={"expr": "1d20", "author": "Ana", "visibility": "public"},
        )
        assert resp.status_code == 200
        envelope = resp.json()
        roll_id = envelope["id"]

        # WS recebe broadcast
        broadcast = ws.receive_json()
        assert broadcast["type"] == "dice.result"
        assert broadcast["roll"]["id"] == roll_id
        assert broadcast["visibility"] == "public"
    finally:
        ws_ctx.__exit__(None, None, None)


def test_rest_gm_only_as_player_returns_403(make_dice_app):
    """REST gm_only como player retorna 403 com code forbidden."""
    client = TestClient(make_dice_app())
    resp = client.post(
        "/api/modules/dice/roll",
        json={"expr": "1d20", "author": "Ana", "visibility": "gm_only"},
    )
    assert resp.status_code == 403
    detail = resp.json()
    assert detail["detail"]["code"] == "forbidden"


def test_rest_rate_limit_returns_429(make_dice_app):
    """REST estoura rate limit com 429 e code rate_limited."""
    # dice_rate_limit="2/10s" permite 2 requisições
    client = TestClient(make_dice_app(dice_rate_limit="2/10s"))

    # Primeira rolagem - ok
    resp1 = client.post(
        "/api/modules/dice/roll",
        json={"expr": "1d6", "author": "Ana", "visibility": "public"},
    )
    assert resp1.status_code == 200

    # Segunda rolagem - ok
    resp2 = client.post(
        "/api/modules/dice/roll",
        json={"expr": "1d6", "author": "Ana", "visibility": "public"},
    )
    assert resp2.status_code == 200

    # Terceira rolagem - rate limited
    resp3 = client.post(
        "/api/modules/dice/roll",
        json={"expr": "1d6", "author": "Ana", "visibility": "public"},
    )
    assert resp3.status_code == 429
    detail = resp3.json()
    assert detail["detail"]["code"] == "rate_limited"


def test_ws_preserves_dice_error_on_forbidden(make_dice_app):
    """WS preserva dice.error: player tenta gm_only e recebe error com code forbidden."""
    client = TestClient(make_dice_app())
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "welcome"

        ws.send_json(
            {
                "type": "dice.roll",
                "request_id": "c-gm-err",
                "expr": "1d20",
                "visibility": "gm_only",
            }
        )
        error = ws.receive_json()
        assert error["type"] == "dice.error"
        assert error["code"] == "forbidden"
        assert error["request_id"] == "c-gm-err"

        # Não recebe dice.result dessa tentativa
        # (próxima mensagem seria de outra ação, não esta)

