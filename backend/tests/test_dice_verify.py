import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _client(tmp_path, **overrides):
    db_path = tmp_path / "vtt-test.db"
    settings = Settings(
        frontend_dist=Path(overrides.pop("frontend_dist", "__missing_dist__")),
        database_url=overrides.pop("database_url", f"sqlite:///{db_path}"),
        **overrides,
    )
    return TestClient(create_app(settings)), db_path


def test_rest_roll_history_and_persistence_across_restart(tmp_path):
    client, db_path = _client(tmp_path)

    first = client.post(
        "/api/modules/dice/roll",
        json={"expr": "2d6+1", "author": "Ana"},
    )
    assert first.status_code == 200
    roll = first.json()
    assert roll["author"] == "Ana"
    assert roll["formula"] == "2d6+1"
    assert roll["summary"].startswith("2d6+1 → ")
    assert roll["counters"]["total"] == sum(d["face"] for d in roll["dice"]) + 1
    assert roll["visibility"] == "public"
    assert set(roll["packs"]) >= {"core"}

    second = client.post(
        "/api/modules/dice/roll",
        json={"expr": "1d20", "author": "Bia"},
    ).json()

    listed = client.get("/api/modules/dice/rolls?limit=50").json()
    assert [item["id"] for item in listed] == [second["id"], roll["id"]]

    page = client.get(f"/api/modules/dice/rolls?limit=1&before_id={second['id']}").json()
    assert [item["id"] for item in page] == [roll["id"]]

    # "Reinicia" o servidor: app novo, mesmo arquivo SQLite.
    restarted, _ = _client(tmp_path)
    assert restarted.get(f"/api/modules/dice/rolls/{roll['id']}").json() == roll
    assert [item["id"] for item in restarted.get("/api/modules/dice/rolls").json()] == [
        second["id"],
        roll["id"],
    ]

    packs = restarted.get("/api/modules/dice/packs").json()
    assert packs["library"] == "astragal"
    assert packs["library_version"] == "0.1.0"
    assert "pbta" in packs["packs"]
    assert db_path.exists()


def test_verify_accepts_intact_record_and_rejects_tampered_record(tmp_path):
    client, db_path = _client(tmp_path)
    roll = client.post("/api/modules/dice/roll", json={"expr": "4d6kh3"}).json()

    intact = client.get(f"/api/modules/dice/rolls/{roll['id']}/verify")
    assert intact.status_code == 200
    assert intact.json() == {"ok": True, "problems": [], "warnings": []}

    # Adultera o record persistido (total + 1) e verifica de novo.
    connection = sqlite3.connect(db_path)
    try:
        record_json = connection.execute(
            "SELECT record_json FROM dice_rolls WHERE id = ?", (roll["id"],)
        ).fetchone()[0]
        import json

        tampered = json.loads(record_json)
        tampered["result"]["counters"]["total"] += 1
        connection.execute(
            "UPDATE dice_rolls SET record_json = ? WHERE id = ?",
            (json.dumps(tampered), roll["id"]),
        )
        connection.commit()
    finally:
        connection.close()

    tampered_response = client.get(f"/api/modules/dice/rolls/{roll['id']}/verify")
    assert tampered_response.status_code == 200
    body = tampered_response.json()
    assert body["ok"] is False
    assert body["problems"]

    # O GET normal prefere o record persistido (fonte de verdade).
    fetched = client.get(f"/api/modules/dice/rolls/{roll['id']}").json()
    assert fetched["record"]["result"]["counters"]["total"] == tampered["result"]["counters"]["total"]


def test_rest_validation_errors_and_not_found(tmp_path):
    client, _ = _client(tmp_path)

    invalid = client.post("/api/modules/dice/roll", json={"expr": "4d6kj3"})
    assert invalid.status_code == 400
    detail = invalid.json()["detail"]
    assert detail["code"] == "invalid_formula"
    assert detail["position"] == 3

    too_many = client.post("/api/modules/dice/roll", json={"expr": "101d6"})
    assert too_many.status_code == 400
    assert too_many.json()["detail"]["code"] == "too_many_dice"

    gm_only = client.post(
        "/api/modules/dice/roll", json={"expr": "1d6", "visibility": "gm_only"}
    )
    assert gm_only.status_code == 400
    assert gm_only.json()["detail"]["code"] == "invalid_visibility"

    assert client.get("/api/modules/dice/rolls/999").status_code == 404
    assert client.get("/api/modules/dice/rolls/999/verify").status_code == 404


def test_roll_with_pack_outcomes_are_exposed(tmp_path):
    client, _ = _client(tmp_path)
    roll = client.post("/api/modules/dice/roll", json={"expr": "2d6+1 pbta"}).json()
    assert roll["counters"] == {"total": roll["record"]["result"]["counters"]["total"]}
    assert "pbta.tier" in roll["outcomes"]
    assert "pbta.tier:" in roll["summary"]
    assert roll["packs"]["pbta"]


def test_rest_2d8_envelope_keeps_each_die_face_separate(tmp_path):
    client, _ = _client(tmp_path)
    roll = client.post("/api/modules/dice/roll", json={"expr": "2d8"}).json()
    dice = roll["dice"]
    record_dice = roll["record"]["dice"]
    assert [d["die"] for d in dice] == ["d8", "d8"]
    assert [d["face"] for d in dice] == [int(d["face"]) for d in record_dice]
    assert [d["index"] for d in dice] == [int(d["index"]) for d in record_dice]
    for entry in dice:
        assert entry["index"] == entry["face"] - 1
        assert 1 <= entry["face"] <= 8
    assert roll["counters"]["total"] == sum(d["face"] for d in dice)
    verify = client.get(f"/api/modules/dice/rolls/{roll['id']}/verify").json()
    assert verify["ok"] is True

