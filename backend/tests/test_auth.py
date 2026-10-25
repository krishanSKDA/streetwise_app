"""Staff sign-in, sessions, and the role check on every staff and admin route."""

import re
from datetime import timedelta

import pytest

from streetwise.app import ROUTER, handle
from streetwise.reports.tokens import hash_token
from streetwise.routes.auth import SIGNIN_PER_MINUTE_PER_ADDRESS, SIGNIN_PER_MINUTE_PER_EMAIL
from streetwise.staff.passwords import hash_password, hashlib_pbkdf2, verify_password
from support import NOW, TEST_PASSWORD, SqliteDatabase, add_user, call, make_services, session_from, signed_in


def sign_in_request(email: str, password: str, address: str = "203.0.113.7"):
    return call("POST", "/api/auth/signin", body={"email": email, "password": password}, address=address)


async def test_a_password_hash_never_contains_the_password_and_checks_out() -> None:
    stored = await hash_password(TEST_PASSWORD, hashlib_pbkdf2, iterations=1000)
    assert TEST_PASSWORD not in stored
    assert stored.startswith("pbkdf2_sha256$1000$")
    assert await verify_password(TEST_PASSWORD, stored, hashlib_pbkdf2)
    assert not await verify_password("wrong password!", stored, hashlib_pbkdf2)
    assert not await verify_password(TEST_PASSWORD, "not a hash", hashlib_pbkdf2)


async def test_hashlib_gives_the_same_bytes_as_web_crypto_in_the_workers_runtime() -> None:
    # Measured with crypto.subtle.deriveBits in a local Python Worker (workerd).
    derived = await hashlib_pbkdf2(b"correct horse", b"salt" * 4, 100_000)
    assert derived.hex() == "2ab927a4ec60c98f927e750d27bdbc8f798b3c6ce5399da4dbc44e1b7fc38325"


async def test_signing_in_sets_a_private_cookie_and_stores_only_its_hash(db: SqliteDatabase) -> None:
    await add_user(db, "staff@example.test", "staff")
    response = await handle(sign_in_request("Staff@Example.test ", TEST_PASSWORD), make_services(db))
    assert response.status == 200
    assert response.body["user"] == {"id": 1, "email": "staff@example.test", "role": "staff"}
    cookie = response.headers["Set-Cookie"]
    assert all(flag in cookie for flag in ("HttpOnly", "Secure", "SameSite=Strict", "Path=/"))
    token = session_from(response)
    stored = await db.first("SELECT token_hash FROM sessions")
    assert stored["token_hash"] == hash_token(token) != token


@pytest.mark.parametrize("email, password", [
    ("staff@example.test", "wrong password!"),
    ("nobody@example.test", TEST_PASSWORD),
    ("removed@example.test", TEST_PASSWORD),
])
async def test_wrong_password_unknown_email_and_removed_account_get_the_same_answer(
        db: SqliteDatabase, email: str, password: str) -> None:
    await add_user(db, "staff@example.test", "staff")
    removed = await add_user(db, "removed@example.test", "staff")
    await db.run("UPDATE users SET active = 0 WHERE id = ?1", removed)
    response = await handle(sign_in_request(email, password), make_services(db))
    assert (response.status, response.body["message"]) == (401, "Email or password is wrong")
    assert "Set-Cookie" not in response.headers


async def test_too_many_tries_for_one_email_are_slowed_down(db: SqliteDatabase) -> None:
    await add_user(db, "staff@example.test", "staff")
    for attempt in range(SIGNIN_PER_MINUTE_PER_EMAIL):
        wrong = sign_in_request("staff@example.test", "wrong password!", address=f"203.0.113.{attempt}")
        assert (await handle(wrong, make_services(db))).status == 401
    right = sign_in_request("staff@example.test", TEST_PASSWORD, address="198.51.100.200")
    assert (await handle(right, make_services(db))).status == 429  # even the right password, from a new address
    a_minute_later = make_services(db, now=NOW + timedelta(minutes=1))
    assert (await handle(right, a_minute_later)).status == 200


async def test_too_many_tries_from_one_address_are_slowed_down(db: SqliteDatabase) -> None:
    for attempt in range(SIGNIN_PER_MINUTE_PER_ADDRESS):
        guess = sign_in_request(f"guess{attempt}@example.test", "wrong password!")
        assert (await handle(guess, make_services(db))).status == 401
    assert (await handle(sign_in_request("guess@example.test", "x" * 12), make_services(db))).status == 429


async def test_sign_out_ends_the_session(db: SqliteDatabase) -> None:
    session = await signed_in(db, "staff")
    assert (await handle(call("GET", "/api/auth/me", session=session), make_services(db))).status == 200
    signed_out = await handle(call("POST", "/api/auth/signout", session=session, body={}), make_services(db))
    assert "Max-Age=0" in signed_out.headers["Set-Cookie"]
    assert (await handle(call("GET", "/api/auth/me", session=session), make_services(db))).status == 401


async def test_a_session_expires_after_12_hours(db: SqliteDatabase) -> None:
    session = await signed_in(db, "staff")
    later = make_services(db, now=NOW + timedelta(hours=12))
    assert (await handle(call("GET", "/api/auth/me", session=session), later)).status == 401


async def test_a_removed_account_loses_access_at_once(db: SqliteDatabase) -> None:
    session = await signed_in(db, "staff")
    await db.run("UPDATE users SET active = 0")
    assert (await handle(call("GET", "/api/staff/queue", session=session), make_services(db))).status == 401


def _concrete(path: str) -> str:
    return re.sub(r"\{\w+\}", "x", path)


PROTECTED = [(r.method, _concrete(r.path)) for r in ROUTER.routes if r.path.startswith(("/api/staff", "/api/admin"))]
ADMIN_ONLY = [(method, path) for method, path in PROTECTED if path.startswith("/api/admin")]


def _request(method: str, path: str, session: str | None = None):
    return call(method, path, session=session, body={} if method == "POST" else None)


@pytest.mark.parametrize("method, path", PROTECTED)
async def test_every_staff_and_admin_route_refuses_a_signed_out_caller(db: SqliteDatabase, method: str,
                                                                       path: str) -> None:
    assert (await handle(_request(method, path), make_services(db))).status == 401


@pytest.mark.parametrize("method, path", ADMIN_ONLY)
async def test_every_admin_route_refuses_staff(db: SqliteDatabase, method: str, path: str) -> None:
    session = await signed_in(db, "staff")
    response = await handle(_request(method, path, session), make_services(db))
    assert (response.status, response.body["error"]) == (403, "forbidden")


async def test_an_admin_can_use_the_staff_routes(db: SqliteDatabase) -> None:
    session = await signed_in(db, "admin")
    assert (await handle(call("GET", "/api/staff/queue", session=session), make_services(db))).status == 200


async def test_a_staff_post_must_be_json_so_other_sites_cannot_forge_it(db: SqliteDatabase) -> None:
    session = await signed_in(db, "staff")
    form_post = call("POST", "/api/staff/reports/p-0001/fixed", session=session)
    form_post.headers["content-type"] = "application/x-www-form-urlencoded"
    assert (await handle(form_post, make_services(db))).status == 415


def test_the_route_list_covers_staff_and_admin() -> None:
    assert len(PROTECTED) >= 16 and len(ADMIN_ONLY) >= 8
