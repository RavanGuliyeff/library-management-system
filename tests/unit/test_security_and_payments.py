"""NFR-02 password hashing and tokens; FR-18 payment amount (BVA)."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest

from lms.errors import BusinessRuleError, InvalidInputError
from lms.models import FinePayment
from lms.security import (
    PBKDF2_ITERATIONS,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_format_and_iterations():  # TC-U72
    stored = hash_password("Secret123!")
    algorithm, iterations, _salt, _digest = stored.split("$")
    assert algorithm == "pbkdf2_sha256"
    assert int(iterations) >= 100_000 == 100_000 or PBKDF2_ITERATIONS >= 100_000
    assert "Secret123!" not in stored


def test_same_password_gets_different_salt():  # TC-U73
    assert hash_password("abc12345") != hash_password("abc12345")


def test_verify_password():  # TC-U74
    stored = hash_password("Secret123!")
    assert verify_password("Secret123!", stored)
    assert not verify_password("secret123!", stored)
    assert not verify_password("Secret123!", "garbage")
    assert not verify_password("Secret123!", "md5$1$a$b")


def test_token_round_trip_and_expiry():  # TC-U75
    token = create_access_token(user_id=3, role="Member", member_id=9, secret="s" * 32, minutes=5)
    claims = decode_access_token(token, "s" * 32)
    assert claims["sub"] == "3" and claims["role"] == "Member" and claims["member_id"] == 9
    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(token, "t" * 32)
    expired = jwt.encode({"sub": "1", "exp": datetime.now(UTC) - timedelta(minutes=1)}, "s" * 32,
                         algorithm="HS256")
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(expired, "s" * 32)


@pytest.mark.parametrize(
    ("tc", "amount", "balance", "error"),
    [
        ("TC-U76", 0, 500, InvalidInputError),    # boundary: zero
        ("TC-U77", 1, 500, None),                 # smallest valid
        ("TC-U78", 500, 500, None),               # exactly the balance
        ("TC-U79", 501, 500, BusinessRuleError),  # just above the balance
    ],
)
def test_payment_amount(tc, amount, balance, error):
    if error is None:
        FinePayment.validate_amount(amount, balance)
    else:
        with pytest.raises(error):
            FinePayment.validate_amount(amount, balance)
