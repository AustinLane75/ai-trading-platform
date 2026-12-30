"""Encryption for secrets we must store, such as each user's Alpaca keys.

Fernet (from the `cryptography` package) is authenticated encryption: a value
can't be read or tampered with without the key. The key comes from
BROKER_KEYS_SECRET. Locally it may be left empty, and then one is derived from
JWT_SECRET so development needs no extra setup; production refuses to start
without its own.
"""

import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


class DecryptError(Exception):
    """A stored secret couldn't be read, usually because the key changed."""


@lru_cache
def _fernet(secret: str) -> Fernet:
    # Any string becomes a valid 32-byte Fernet key by hashing it.
    digest = hashlib.sha256(secret.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _current() -> Fernet:
    settings = get_settings()
    secret = (
        settings.broker_keys_secret.get_secret_value()
        if settings.broker_keys_secret
        else "derived-from-jwt:" + settings.jwt_secret
    )
    return _fernet(secret)


def encrypt(value: str) -> str:
    return _current().encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _current().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise DecryptError from exc
