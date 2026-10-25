"""Creates a staff or admin account in D1, local or live. Needed once for the first admin;
after that, an admin adds people on the People screen.

The password is typed in (never an argument, so it stays out of shell history), hashed
here with the same PBKDF2 settings the Worker uses, and only the hash goes to D1.

    uv run python scripts/create_user.py admin@example.com admin --local
    uv run python scripts/create_user.py staff@example.com staff --remote
"""

import argparse
import asyncio
import getpass
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND / "src"))

from streetwise.staff.checks import check_new_user  # noqa: E402
from streetwise.staff.passwords import hash_password, hashlib_pbkdf2  # noqa: E402
from streetwise.timestamps import iso_utc  # noqa: E402
from streetwise.web import ApiError  # noqa: E402


def read_password() -> str:
    password = getpass.getpass("Password (12 characters or more): ")
    if getpass.getpass("Same password again: ") != password:
        sys.exit("The passwords do not match.")
    return password


def insert_sql(email: str, password_hash: str, role: str) -> str:
    # Safe to inline: the email passed check_new_user (no quotes allowed), the hash is
    # base64 and "$", and the role is staff or admin.
    return (f"INSERT INTO users (email, password_hash, role, created_at) "
            f"VALUES ('{email}', '{password_hash}', '{role}', '{iso_utc(datetime.now(UTC))}');")


def run_wrangler(sql: str, where: str) -> int:
    npx = shutil.which("npx")
    if npx is None:
        sys.exit("npx was not found. Install Node.js 22.12 or newer.")
    with tempfile.TemporaryDirectory() as folder:
        sql_file = Path(folder) / "create_user.sql"
        sql_file.write_text(sql, encoding="utf-8")
        command = [npx, "wrangler", "d1", "execute", "streetwise", f"--{where}", "--yes", "--file", str(sql_file)]
        return subprocess.run(command, cwd=BACKEND).returncode


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("email")
    parser.add_argument("role", choices=["staff", "admin"])
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--local", action="store_const", const="local", dest="where")
    where.add_argument("--remote", action="store_const", const="remote", dest="where")
    args = parser.parse_args()

    try:
        email, password, role = check_new_user({"email": args.email, "password": read_password(), "role": args.role})
    except ApiError as error:
        sys.exit("\n".join(error.details or [error.message]))
    password_hash = asyncio.run(hash_password(password, hashlib_pbkdf2))
    code = run_wrangler(insert_sql(email, password_hash, role), args.where)
    print(f"Created {role} {email}." if code == 0 else "Not created; see the wrangler output above.")
    sys.exit(code)


if __name__ == "__main__":
    main()
