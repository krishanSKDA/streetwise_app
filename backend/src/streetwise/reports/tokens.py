"""Report ids (public) and follow tokens (private). Only a hash of a token is stored."""

import hashlib
import hmac
import secrets

# No 0/O or 1/I/L, so an id read out over the phone is not misheard.
ID_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
ID_LENGTH = 6


def new_report_id() -> str:
    return "SW-" + "".join(secrets.choice(ID_ALPHABET) for _ in range(ID_LENGTH))


def new_follow_token() -> str:
    return secrets.token_urlsafe(24)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def token_matches(token: object, stored_hash: str | None) -> bool:
    if not isinstance(token, str) or not token or not stored_hash:
        return False
    return hmac.compare_digest(hash_token(token), stored_hash)


def follow_path(report_id: str, token: str) -> str:
    return f"/follow/{report_id}?t={token}"
