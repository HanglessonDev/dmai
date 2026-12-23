import pytest

from app.modules.dice.limits import RateLimiter, parse_rate_limit, validate_formula
from app.modules.dice.models import DiceError, DiceErrorCode


def test_validate_formula_accepts_astragal_syntax():
    assert validate_formula("  4d6kh3  ") == "4d6kh3"
    assert validate_formula("2d6+1 pbta") == "2d6+1 pbta"


@pytest.mark.parametrize(
    ("expression", "code"),
    [
        ("", DiceErrorCode.INVALID_FORMULA),
        ("   ", DiceErrorCode.INVALID_FORMULA),
        ("d" + "6" * 200, DiceErrorCode.EXPRESSION_TOO_LONG),
        ("1d1001", DiceErrorCode.INVALID_FORMULA),
        ("1d6" + "+1d6" * 21, DiceErrorCode.INVALID_FORMULA),
    ],
)
def test_validate_formula_rejects_abuse(expression, code):
    with pytest.raises(DiceError) as excinfo:
        validate_formula(expression)
    assert excinfo.value.code == code


def test_parse_rate_limit():
    assert parse_rate_limit("10/10s") == (10, 10.0)
    assert parse_rate_limit("5/2") == (5, 2.0)
    with pytest.raises(ValueError):
        parse_rate_limit("rápido")
    with pytest.raises(ValueError):
        parse_rate_limit("0/10s")


def test_rate_limiter_token_bucket():
    limiter = RateLimiter(capacity=2, window_seconds=10)
    assert limiter.allow(1, now=0.0) is True
    assert limiter.allow(1, now=0.1) is True
    assert limiter.allow(1, now=0.2) is False
    assert limiter.allow(2, now=0.2) is True  # chave diferente, bucket próprio
    assert limiter.allow(1, now=5.1) is True  # 5 s → refill de 1 token (0,2/s)


def test_rate_limiter_accepts_string_keys_with_isolated_buckets():
    limiter = RateLimiter(capacity=1, window_seconds=60)
    assert limiter.allow("mcp:gm-agent", now=1000.0)
    assert not limiter.allow("mcp:gm-agent", now=1000.0)
    assert limiter.allow("mcp:alaric-agent", now=1000.0)
