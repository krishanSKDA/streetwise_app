from typing import Any

from streetwise.database import Row
from streetwise.db import users as store
from streetwise.log import log
from streetwise.rate_limit import enforce_rate_limit
from streetwise.reports.tokens import hash_token
from streetwise.services import Services
from streetwise.staff.access import (SESSION_LENGTH, cleared_cookie, new_session_token, require_role,
                                     session_cookie, session_token)
from streetwise.staff.passwords import MAX_PASSWORD_LENGTH, UNKNOWN_USER_HASH, verify_password
from streetwise.web import ApiError, ApiRequest, ApiResponse, client_address, ok, read_json, require_json_content_type

SIGNIN_PER_MINUTE_PER_ADDRESS = 10
SIGNIN_PER_MINUTE_PER_EMAIL = 5
MAX_SIGNIN_BODY_BYTES = 4 * 1024


def _wrong_credentials() -> ApiError:
    # The same answer for an unknown email, a wrong password and a removed account.
    return ApiError(401, "wrong_credentials", "Email or password is wrong")


def user_view(user: Row) -> dict[str, Any]:
    return {"id": user["id"], "email": user["email"], "role": user["role"]}


def _read_credentials(request: ApiRequest) -> tuple[str, str]:
    body = read_json(request, MAX_SIGNIN_BODY_BYTES)
    email = body.get("email") if isinstance(body, dict) else None
    password = body.get("password") if isinstance(body, dict) else None
    if not isinstance(email, str) or not isinstance(password, str) or not email.strip() or not password:
        raise ApiError(400, "invalid_signin", "Enter your email and password")
    return email.strip().lower(), password


async def sign_in(request: ApiRequest, services: Services) -> ApiResponse:
    """Too many tries are slowed down per address and per email, counted in D1."""
    require_json_content_type(request)
    now = services.now()
    await enforce_rate_limit(services.db, "signin", client_address(request), SIGNIN_PER_MINUTE_PER_ADDRESS, now)
    email, password = _read_credentials(request)
    await enforce_rate_limit(services.db, "signin-email", email, SIGNIN_PER_MINUTE_PER_EMAIL, now)

    user = await store.find_user_by_email(services.db, email)
    # An unknown email still runs the hash, so it takes as long as a wrong password.
    stored_hash = user["password_hash"] if user else UNKNOWN_USER_HASH
    valid = len(password) <= MAX_PASSWORD_LENGTH and await verify_password(password, stored_hash, services.pbkdf2)
    if not (user and user["active"] and valid):
        log("signin_failed")
        raise _wrong_credentials()

    token = new_session_token()
    await store.delete_expired_sessions(services.db, now)
    await store.create_session(services.db, hash_token(token), user["id"], now, now + SESSION_LENGTH)
    log("signin", user_id=user["id"])
    return ApiResponse(200, {"user": user_view(user)}, {"Set-Cookie": session_cookie(token)})


async def sign_out(request: ApiRequest, services: Services) -> ApiResponse:
    token = session_token(request)
    if token:
        await store.delete_session(services.db, hash_token(token))
    return ApiResponse(200, {"ok": True}, {"Set-Cookie": cleared_cookie()})


async def me(request: ApiRequest, services: Services) -> ApiResponse:
    user = await require_role(request, services, "staff")
    return ok({"user": user_view(user)})
