"""Password hashes: PBKDF2-HMAC-SHA256 with a random salt, stored as
pbkdf2_sha256$<iterations>$<salt base64>$<hash base64>. Plain passwords are never stored.

The Workers Python runtime has no hashlib.pbkdf2_hmac, so production derives the key with
Web Crypto (cloudflare.py) and the tests and scripts use hashlib. Both give the same bytes.
"""

import base64
import hashlib
import hmac
import secrets
from typing import Awaitable, Callable

# The most Web Crypto allows on Workers. Stored in each hash, so it can be raised later
# without breaking existing passwords.
ITERATIONS = 100_000
SALT_BYTES = 16
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 200
SCHEME = "pbkdf2_sha256"

Pbkdf2 = Callable[[bytes, bytes, int], Awaitable[bytes]]


async def hashlib_pbkdf2(password: bytes, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password, salt, iterations)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


async def hash_password(password: str, pbkdf2: Pbkdf2, iterations: int = ITERATIONS) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    derived = await pbkdf2(password.encode(), salt, iterations)
    return f"{SCHEME}${iterations}${_b64(salt)}${_b64(derived)}"


async def verify_password(password: str, stored: str, pbkdf2: Pbkdf2) -> bool:
    try:
        scheme, iterations, salt, expected = stored.split("$")
        if scheme != SCHEME:
            return False
        derived = await pbkdf2(password.encode(), base64.b64decode(salt), int(iterations))
    except ValueError:
        return False
    return hmac.compare_digest(derived, base64.b64decode(expected))


# Checked when the email is unknown, so an unknown email takes as long as a wrong password.
UNKNOWN_USER_HASH = f"{SCHEME}${ITERATIONS}${_b64(bytes(SALT_BYTES))}${_b64(bytes(32))}"
