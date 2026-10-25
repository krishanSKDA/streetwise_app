"""Who is calling: the session cookie, and the role check every staff route starts with."""

import secrets
from datetime import timedelta
from http.cookies import CookieError, SimpleCookie

from streetwise.database import Row
from streetwise.db import users as store
from streetwise.reports.tokens import hash_token
from streetwise.services import Services
from streetwise.web import ApiError, ApiRequest, require_json_content_type

COOKIE = "sw_session"
SESSION_LENGTH = timedelta(hours=12)
ROLE_RANK = {"staff": 1, "admin": 2}  # an admin can do everything staff can


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def session_cookie(token: str) -> str:
    # HttpOnly: page scripts cannot read it. Secure: HTTPS only (browsers allow localhost).
    max_age = int(SESSION_LENGTH.total_seconds())
    return f"{COOKIE}={token}; Path=/; Max-Age={max_age}; HttpOnly; Secure; SameSite=Strict"


def cleared_cookie() -> str:
    return f"{COOKIE}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Strict"


def session_token(request: ApiRequest) -> str | None:
    cookie = SimpleCookie()
    try:
        cookie.load(request.headers.get("cookie", ""))
    except CookieError:
        return None
    morsel = cookie.get(COOKIE)
    return morsel.value if morsel and morsel.value else None


async def current_user(request: ApiRequest, services: Services) -> Row | None:
    token = session_token(request)
    if token is None:
        return None
    return await store.find_session_user(services.db, hash_token(token), services.now())


async def require_role(request: ApiRequest, services: Services, role: str) -> Row:
    """The first line of every staff route. 401 when signed out, 403 when the role is too low."""
    if request.method != "GET":
        require_json_content_type(request)
    user = await current_user(request, services)
    if user is None:
        raise ApiError(401, "signed_out", "Please sign in")
    if ROLE_RANK[user["role"]] < ROLE_RANK[role]:
        raise ApiError(403, "forbidden", "Only an admin can do this")
    return user
