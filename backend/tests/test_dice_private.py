"""Rolagens privadas do mestre (`gm_only`): visibilidade por papel no servidor."""

from fastapi.testclient import TestClient


def _gm_client(app, password="segredo"):
    client = TestClient(app)
    response = client.post("/api/auth/gm/setup", json={"password": password})
    if response.status_code == 409:
        response = client.post("/api/auth/gm/login", json={"password": password})
    assert response.status_code == 200
    assert response.json()["role"] == "gm"
    return client


def _connect(client):
    context = client.websocket_connect("/ws")
    ws = context.__enter__()
    assert ws.receive_json()["type"] == "welcome"
    return context, ws


def test_ws_gm_only_reaches_only_gm_connections(make_dice_app):
    app = make_dice_app()
    gm = _gm_client(app)
    player = TestClient(app)
    gm_ctx, ws_gm = _connect(gm)
    player_ctx, ws_player = _connect(player)
    try:
        ws_gm.send_json(
            {
                "type": "dice.roll",
                "request_id": "priv-1",
                "expr": "1d20",
                "visibility": "gm_only",
                "author": "Mestre",
            }
        )
        private = ws_gm.receive_json()
        assert private["type"] == "dice.result"
        assert private["request_id"] == "priv-1"
        assert private["visibility"] == "gm_only"
        assert private["roll"]["visibility"] == "gm_only"
        roll_id = private["roll"]["id"]

        # O jogador não recebeu a privada: a próxima mensagem dele é uma pública.
        ws_gm.send_json({"type": "dice.roll", "request_id": "pub-1", "expr": "1d6"})
        gm_public = ws_gm.receive_json()
        player_public = ws_player.receive_json()
        assert gm_public["type"] == "dice.result"
        assert gm_public["request_id"] == "pub-1"
        assert gm_public["visibility"] == "public"
        assert player_public["type"] == "dice.result"
        assert player_public["request_id"] == "pub-1"
        assert player_public["roll"]["id"] != roll_id

        # REST também filtra por papel.
        assert [r["id"] for r in gm.get("/api/modules/dice/rolls").json()] == [
            player_public["roll"]["id"],
            roll_id,
        ]
        assert [r["id"] for r in player.get("/api/modules/dice/rolls").json()] == [
            player_public["roll"]["id"]
        ]
        assert gm.get(f"/api/modules/dice/rolls/{roll_id}").status_code == 200
        assert player.get(f"/api/modules/dice/rolls/{roll_id}").status_code == 404
        assert player.get(f"/api/modules/dice/rolls/{roll_id}/verify").status_code == 404
        assert gm.get(f"/api/modules/dice/rolls/{roll_id}/verify").json()["ok"] is True
    finally:
        gm_ctx.__exit__(None, None, None)
        player_ctx.__exit__(None, None, None)


def test_player_cannot_roll_gm_only_through_ws_or_rest(make_dice_app):
    app = make_dice_app()
    _gm_client(app)
    player = TestClient(app)

    rest = player.post(
        "/api/modules/dice/roll",
        json={"expr": "1d20", "visibility": "gm_only", "author": "Mestre"},
    )
    assert rest.status_code == 400
    assert rest.json()["detail"]["code"] == "invalid_visibility"

    with player.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "welcome"
        ws.send_json(
            {
                "type": "dice.roll",
                "request_id": "fake-gm",
                "expr": "1d20",
                "visibility": "gm_only",
            }
        )
        error = ws.receive_json()
        assert error["type"] == "dice.error"
        assert error["code"] == "invalid_visibility"
        assert error["request_id"] == "fake-gm"

    assert player.get("/api/modules/dice/rolls").json() == []


def test_player_history_pagination_skips_private_rolls(make_dice_app):
    app = make_dice_app()
    gm = _gm_client(app)
    player = TestClient(app)

    public = gm.post("/api/modules/dice/roll", json={"expr": "1d6"}).json()
    private = gm.post(
        "/api/modules/dice/roll", json={"expr": "1d20", "visibility": "gm_only"}
    ).json()
    assert private["visibility"] == "gm_only"

    # Com limit=1, o jogador recebe a pública mais recente (não a privada).
    listed = player.get("/api/modules/dice/rolls?limit=1").json()
    assert [item["id"] for item in listed] == [public["id"]]
    assert [item["id"] for item in gm.get("/api/modules/dice/rolls?limit=1").json()] == [
        private["id"]
    ]


def test_private_roll_persists_and_stays_hidden_after_restart(tmp_path, make_dice_app):
    first = make_dice_app()
    gm = _gm_client(first)
    private = gm.post(
        "/api/modules/dice/roll",
        json={"expr": "2d8", "visibility": "gm_only", "author": "Mestre"},
    ).json()
    assert private["visibility"] == "gm_only"
    assert private["record"]["result"]["counters"]["total"] == sum(
        d["face"] for d in private["dice"]
    )

    restarted = make_dice_app()
    player = TestClient(restarted)
    assert player.get("/api/modules/dice/rolls").json() == []
    assert player.get(f"/api/modules/dice/rolls/{private['id']}").status_code == 404

    gm_again = TestClient(restarted)
    assert gm_again.post(
        "/api/auth/gm/login", json={"password": "segredo"}
    ).status_code == 200
    fetched = gm_again.get(f"/api/modules/dice/rolls/{private['id']}").json()
    assert fetched == private
    assert gm_again.get(f"/api/modules/dice/rolls/{private['id']}/verify").json()[
        "ok"
    ] is True
