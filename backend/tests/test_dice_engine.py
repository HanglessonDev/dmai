import json

import pytest

from app.modules.dice.engine import Engine, EngineError


def test_roll_record_known_answer_fixed_seed():
    record = Engine().roll("4d6kh3", seed="demo")
    assert record["format"] == "astragal-record/1"
    assert record["formula"] == "4d6kh3"
    assert record["result"]["counters"] == {"total": 8}
    assert record["result"]["outcomes"] == {}
    assert record["seed"] == "demo"
    assert record["generator"] == "sha256-ctr/1"
    assert [d["face"] for d in record["dice"]] == ["4", "2", "2", "2"]
    assert [d["dropped_by"] for d in record["dice"]] == [None, None, None, "kh"]


def test_pbta_and_cofd_packs_are_loaded():
    engine = Engine()

    pbta = engine.roll("2d6+1 pbta", seed="demo")
    assert pbta["result"]["counters"] == {"total": 7}
    assert pbta["result"]["outcomes"] == {"pbta.tier": "weak hit"}

    cofd = engine.roll("8d10 cofd", seed="demo")
    assert cofd["result"]["counters"] == {"successes": 0}
    assert cofd["result"]["outcomes"]["cofd.tier"] == "failure"


def test_syntax_error_reports_position():
    with pytest.raises(EngineError) as excinfo:
        Engine().roll("4d6kj3", seed="demo")
    error = excinfo.value
    assert error.code == "invalid_formula"
    assert error.position == 3
    assert "unknown operator 'kj'" in error.message


def test_too_many_dice_maps_to_specific_code():
    engine = Engine(max_dice=5)
    with pytest.raises(EngineError) as excinfo:
        engine.roll("6d6", seed="demo")
    assert excinfo.value.code == "too_many_dice"


def test_verify_accepts_intact_record_and_rejects_tampering():
    engine = Engine()
    record = engine.roll("2d6+1", seed="demo")
    ok = engine.verify(record)
    assert ok.ok is True
    assert ok.problems == ()

    tampered = json.loads(json.dumps(record))
    tampered["result"]["counters"]["total"] += 1
    result = engine.verify(tampered)
    assert result.ok is False
    assert result.problems


def test_verify_survives_corrupted_record():
    result = Engine().verify({"format": "astragal-record/1", "formula": "1d6"})
    assert result.ok is False
    assert result.problems


def test_2d8_dice_are_independent_entries_not_copies():
    engine = Engine()
    pairs = []
    for i in range(512):
        record = engine.roll("2d8", seed=f"indep-{i}")
        dice = record["dice"]
        assert [d["die"] for d in dice] == ["d8", "d8"]
        faces = [int(d["face"]) for d in dice]
        assert all(1 <= face <= 8 for face in faces)
        # `index` no astragal é o índice da FACE (0-based), não a posição do dado
        assert [d["index"] for d in dice] == [face - 1 for face in faces]
        assert record["result"]["counters"]["total"] == sum(faces)
        pairs.append(tuple(faces))

    # Cada posição percorre todas as faces e os pares ordenados cobrem 8x8:
    # o segundo dado não é cópia do primeiro nem depende do valor dele.
    assert {a for a, _ in pairs} == set(range(1, 9))
    assert {b for _, b in pairs} == set(range(1, 9))
    assert set(pairs) == {(a, b) for a in range(1, 9) for b in range(1, 9)}
    assert any(a == b for a, b in pairs)
    assert any(a != b for a, b in pairs)

    # Mesma seed reproduz o par; seed diferente tende a mudar.
    assert engine.roll("2d8", seed="x")["dice"] == engine.roll("2d8", seed="x")["dice"]
    assert engine.roll("2d8", seed="x")["dice"] != engine.roll("2d8", seed="y")["dice"]


def test_tampering_one_die_face_breaks_verify():
    engine = Engine()
    record = engine.roll("2d8", seed="tamper")
    tampered = json.loads(json.dumps(record))
    first_face = int(tampered["dice"][0]["face"])
    tampered["dice"][0]["face"] = str((first_face % 8) + 1)
    tampered["dice"][0]["index"] = int(tampered["dice"][0]["face"]) - 1
    result = engine.verify(tampered)
    assert result.ok is False
    assert result.problems
