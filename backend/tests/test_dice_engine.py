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


def test_all_shipped_packs_are_loaded():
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
