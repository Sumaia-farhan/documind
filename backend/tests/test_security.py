import pytest

from app.core.exceptions import AppError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
    verify_password,
)


def test_password_hash_roundtrip():
    h = hash_password("s3cret-pass")
    assert h.startswith("$argon2id$")
    assert verify_password(h, "s3cret-pass")
    assert not verify_password(h, "wrong")
    assert not verify_password("not-a-hash", "s3cret-pass")


def test_access_token_roundtrip_and_tamper():
    token = create_access_token("abc", 3, "sid")
    payload = decode_access_token(token)
    assert (payload["sub"], payload["ver"], payload["sid"]) == ("abc", 3, "sid")
    with pytest.raises(AppError) as err:
        decode_access_token(token[:-2] + ("aa" if token[-2:] != "aa" else "bb"))
    assert err.value.status_code == 401


def test_token_hash_is_stable_and_not_plaintext():
    assert hash_token("t") == hash_token("t")
    assert hash_token("t") != "t"
