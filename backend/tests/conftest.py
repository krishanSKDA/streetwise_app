import pytest

from support import SqliteDatabase


@pytest.fixture
def db() -> SqliteDatabase:
    return SqliteDatabase()
