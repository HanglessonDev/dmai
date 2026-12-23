"""Camada de papéis do core: senha do mestre, cookie assinado e sessão."""

from fastapi.testclient import TestClient


def test_session_defaults_to_player_and_allows_local_setup(make_dice_app):
    client = TestClient(make_dice_app())
    session = client.get("/api/auth/session").json()
    assert session == {
        "role": "player",
        "gm_configured": False,
        "setup_allowed": True,
    }


def test_setup_login_logout_and_role_cookie(make_dice_app):
    client = TestClient(make_dice_app())

    short = client.post("/api/auth/gm/setup", json={"password": "abc"})
    assert short.status_code == 400
    assert short.json()["detail"]["code"] == "invalid_password"

    created = client.post("/api/auth/gm/setup", json={"password": "segredo"})
    assert created.status_code == 200
    assert created.json()["role"] == "gm"
    assert created.json()["gm_configured"] is True
    assert client.get("/api/auth/session").json()["role"] == "gm"

    again = client.post("/api/auth/gm/setup", json={"password": "outra"})
    assert again.status_code == 409
    assert again.json()["detail"]["code"] == "already_configured"

    logged_out = client.post("/api/auth/gm/logout")
    assert logged_out.status_code == 200
    assert logged_out.json()["role"] == "player"
    assert client.get("/api/auth/session").json()["role"] == "player"

    wrong = client.post("/api/auth/gm/login", json={"password": "errada"})
    assert wrong.status_code == 401
    assert wrong.json()["detail"]["code"] == "invalid_password"
    assert client.get("/api/auth/session").json()["role"] == "player"

    ok = client.post("/api/auth/gm/login", json={"password": "segredo"})
    assert ok.status_code == 200
    assert ok.json()["role"] == "gm"
    assert client.get("/api/auth/session").json()["role"] == "gm"


def test_setup_persists_across_restart_without_plaintext_password(tmp_path, make_dice_app):
    first_app = make_dice_app()
    first = TestClient(first_app)
    assert first.post("/api/auth/gm/setup", json={"password": "segredo-forte"}).status_code == 200

    db_bytes = (tmp_path / "vtt-test.db").read_bytes()
    assert b"segredo-forte" not in db_bytes

    restarted = TestClient(make_dice_app())
    assert restarted.get("/api/auth/session").json()["gm_configured"] is True
    # Novo cliente (outro navegador) continua sendo jogador até logar.
    assert restarted.get("/api/auth/session").json()["role"] == "player"
    login = restarted.post("/api/auth/gm/login", json={"password": "segredo-forte"})
    assert login.status_code == 200
    assert login.json()["role"] == "gm"


def test_remote_host_cannot_setup_gm_password(make_dice_app):
    # Simula acesso via túnel: o backend vê 127.0.0.1, mas o Host é público.
    remote = TestClient(make_dice_app(), base_url="http://mesa.example.com")
    session = remote.get("/api/auth/session").json()
    assert session["setup_allowed"] is False

    blocked = remote.post("/api/auth/gm/setup", json={"password": "segredo"})
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "forbidden"
    assert remote.get("/api/auth/session").json()["gm_configured"] is False


def test_tampered_cookie_is_not_gm(make_dice_app):
    client = TestClient(make_dice_app())
    client.cookies.set("vtt_gm_session", "cookie-forjado")
    assert client.get("/api/auth/session").json()["role"] == "player"


def test_setup_on_non_sqlite_database_uses_memory(make_dice_app):
    client = TestClient(make_dice_app(database_url="postgresql+psycopg://user@localhost/vtt"))
    assert client.post("/api/auth/gm/setup", json={"password": "segredo"}).status_code == 200
    assert client.get("/api/auth/session").json()["role"] == "gm"
