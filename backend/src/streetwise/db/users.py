from datetime import datetime

from streetwise.database import Database, Row
from streetwise.timestamps import iso_utc

USER_COLUMNS = "id, email, role, active, created_at"


async def find_user_by_email(db: Database, email: str) -> Row | None:
    # Inactive accounts are found too; the caller refuses them with the same message.
    return await db.first("SELECT id, email, role, active, password_hash FROM users WHERE email = ?1", email)


async def get_user(db: Database, user_id: int) -> Row | None:
    return await db.first(f"SELECT {USER_COLUMNS} FROM users WHERE id = ?1", user_id)


async def list_users(db: Database) -> list[Row]:
    return await db.all(f"SELECT {USER_COLUMNS} FROM users ORDER BY active DESC, role, email")


async def insert_user(db: Database, email: str, password_hash: str, role: str, now: datetime) -> Row:
    return await db.first(
        f"""INSERT INTO users (email, password_hash, role, created_at) VALUES (?1, ?2, ?3, ?4)
            RETURNING {USER_COLUMNS}""",
        email, password_hash, role, iso_utc(now),
    )


async def update_user(db: Database, user_id: int, changes: dict[str, object]) -> None:
    # Column names come from our own code (routes/admin.py), never from the request.
    assignments = ", ".join(f"{column} = ?{i}" for i, column in enumerate(changes, start=2))
    await db.run(f"UPDATE users SET {assignments} WHERE id = ?1", user_id, *changes.values())


async def create_session(db: Database, token_hash: str, user_id: int, now: datetime, expires: datetime) -> None:
    await db.run(
        "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?1, ?2, ?3, ?4)",
        token_hash, user_id, iso_utc(now), iso_utc(expires),
    )


async def find_session_user(db: Database, token_hash: str, now: datetime) -> Row | None:
    """The signed-in user, read fresh on every call: a role change or a removed account
    takes effect at once, not when the session ends."""
    return await db.first(
        """SELECT u.id, u.email, u.role, u.active, u.created_at FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?1 AND s.expires_at > ?2 AND u.active = 1""",
        token_hash, iso_utc(now),
    )


async def delete_session(db: Database, token_hash: str) -> None:
    await db.run("DELETE FROM sessions WHERE token_hash = ?1", token_hash)


async def delete_user_sessions(db: Database, user_id: int) -> None:
    await db.run("DELETE FROM sessions WHERE user_id = ?1", user_id)


async def delete_expired_sessions(db: Database, now: datetime) -> None:
    await db.run("DELETE FROM sessions WHERE expires_at <= ?1", iso_utc(now))
