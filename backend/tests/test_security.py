import uuid

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
    verify_password,
)


def test_password_hash_round_trip() -> None:
    hashed = hash_password("a-long-password")
    assert hashed != "a-long-password"
    assert verify_password("a-long-password", hashed)
    assert not verify_password("wrong-password", hashed)


def test_verify_handles_garbage_hash() -> None:
    assert not verify_password("anything", "not-a-hash")


def test_access_token_round_trip() -> None:
    user_id = uuid.uuid4()
    token, expires_in = create_access_token(user_id)
    assert expires_in == 15 * 60
    assert decode_access_token(token) == user_id


def test_tampered_token_is_rejected() -> None:
    token, _ = create_access_token(uuid.uuid4())
    assert decode_access_token(token[:-2] + "xx") is None


def test_refresh_tokens_are_stored_hashed() -> None:
    assert len(hash_token("abc")) == 64
    assert hash_token("abc") != "abc"
