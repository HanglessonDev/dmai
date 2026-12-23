from fastapi.testclient import TestClient

from app.core.audit import SqliteAuditLog
from app.core.idempotency import SqliteIdempotencyStore


def test_health_reports_enabled_modules(make_dice_app):
    client = TestClient(make_dice_app())
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["modules"] == ["initiative", "dice", "mcp"]
    assert body["connections"] == 0


def test_public_config_exposes_dice_3d(make_dice_app):
    client = TestClient(make_dice_app())
    assert client.get("/api/config").json() == {"dice_3d": "auto"}


def test_initiative_module_routes_work(make_dice_app):
    client = TestClient(make_dice_app())
    # Mutação de combate é GM-only; jogador lê, mas não altera.
    forbidden = client.post(
        "/api/modules/initiative/entries", json={"name": "Alaric", "value": 19}
    )
    assert forbidden.status_code == 403
    assert client.post("/api/auth/gm/setup", json={"password": "segredo"}).status_code == 200
    created = client.post(
        "/api/modules/initiative/entries", json={"name": "Alaric", "value": 19}
    )
    assert created.status_code == 201
    client.post("/api/modules/initiative/entries", json={"name": "Goblin", "value": 12})

    listed = client.get("/api/modules/initiative/entries").json()
    assert [entry["name"] for entry in listed] == ["Alaric", "Goblin"]

    assert client.post("/api/modules/initiative/next").json() == {"turn": 1}
    assert client.delete("/api/modules/initiative/entries/1").json() == {"removed": True}
    assert client.delete("/api/modules/initiative/entries/1").status_code == 404


def test_disabled_module_is_not_mounted(make_dice_app):
    client = TestClient(make_dice_app(enabled_modules=()))
    assert client.get("/api/modules/initiative/entries").status_code == 404
    assert client.get("/api/modules/dice/packs").status_code == 404
    assert client.get("/api/health").json()["modules"] == []


def test_websocket_welcome_and_chat_broadcast(make_dice_app):
    client = TestClient(make_dice_app())
    with client.websocket_connect("/ws") as ws:
        welcome = ws.receive_json()
        assert welcome["type"] == "welcome"

        ws.send_json({"type": "chat", "text": "olá", "author": "Ana"})
        broadcast = ws.receive_json()
        assert broadcast == {"type": "chat", "text": "olá", "author": "Ana"}

        ws.send_json({"type": "ping"})
        assert ws.receive_json() == {"type": "pong"}


def test_spa_serves_built_frontend(tmp_path, make_dice_app):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>ok</html>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")

    client = TestClient(make_dice_app(frontend_dist=dist))
    assert client.get("/").text == "<html>ok</html>"
    assert client.get("/campanha/123").text == "<html>ok</html>"  # fallback da SPA
    assert client.get("/assets/app.js").text == "console.log(1)"
    assert client.get("/api/nao-existe").status_code == 404


def test_enabling_mcp_alone_pulls_its_dependencies(make_dice_app):
    client = TestClient(make_dice_app(enabled_modules=("mcp",), mcp_token="test-token"))
    modules = client.get("/api/health").json()["modules"]
    assert modules == ["dice", "initiative", "mcp"]


def test_create_app_registers_core_audit_and_idempotency(make_dice_app):
    app = make_dice_app()
    assert isinstance(app.state.audit_log, SqliteAuditLog)
    assert isinstance(app.state.idempotency, SqliteIdempotencyStore)
    assert app.state.audit_log.recent() == []
    assert app.state.idempotency.lookup(
        client_id="gm-agent",
        action="dice_roll",
        key="chave-1",
        args={"formula": "1d20"},
    ) is None


def test_health_unchanged_after_core_wiring(make_dice_app):
    client = TestClient(make_dice_app())
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert isinstance(payload["modules"], list)
    assert isinstance(payload["connections"], int)
