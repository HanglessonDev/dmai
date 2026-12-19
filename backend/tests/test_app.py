from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_app(**overrides):
    settings = Settings(
        frontend_dist=Path(overrides.pop("frontend_dist", "__missing_dist__")),
        **overrides,
    )
    return create_app(settings)


def test_health_reports_enabled_modules():
    client = TestClient(make_app())
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["modules"] == ["initiative"]
    assert body["connections"] == 0


def test_initiative_module_routes_work():
    client = TestClient(make_app())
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


def test_disabled_module_is_not_mounted():
    client = TestClient(make_app(enabled_modules=()))
    assert client.get("/api/modules/initiative/entries").status_code == 404
    assert client.get("/api/health").json()["modules"] == []


def test_websocket_welcome_and_chat_broadcast():
    client = TestClient(make_app())
    with client.websocket_connect("/ws") as ws:
        welcome = ws.receive_json()
        assert welcome["type"] == "welcome"

        ws.send_json({"type": "chat", "text": "olá", "author": "Ana"})
        broadcast = ws.receive_json()
        assert broadcast == {"type": "chat", "text": "olá", "author": "Ana"}

        ws.send_json({"type": "ping"})
        assert ws.receive_json() == {"type": "pong"}


def test_spa_serves_built_frontend(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>ok</html>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")

    client = TestClient(make_app(frontend_dist=dist))
    assert client.get("/").text == "<html>ok</html>"
    assert client.get("/campanha/123").text == "<html>ok</html>"  # fallback da SPA
    assert client.get("/assets/app.js").text == "console.log(1)"
    assert client.get("/api/nao-existe").status_code == 404
