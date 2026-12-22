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
        assert error["code"] == "invalid_visibility"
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

