"""The only module that talks to the JavaScript runtime (Pyodide FFI): D1 and Workers AI.
Everything else is plain Python, so it runs under pytest on any machine.
"""

from typing import Any

from js import Object, Uint8Array, crypto
from pyodide.ffi import JsProxy, jsnull
from pyodide.ffi import to_js as _to_js

from streetwise.database import Row


def to_js(value: Any) -> Any:
    return _to_js(value, dict_converter=Object.fromEntries)


def _without_jsnull(value: Any) -> Any:
    """JavaScript null converts to pyodide's jsnull, not None, even inside rows; a check
    like `row["reviewed_by"] is None` would then be wrong. Turn every jsnull into None."""
    if value is jsnull:
        return None
    if isinstance(value, dict):
        return {key: _without_jsnull(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_without_jsnull(item) for item in value]
    return value


def to_py(value: Any) -> Any:
    if value is None or value is jsnull:
        return None
    return _without_jsnull(value.to_py() if isinstance(value, JsProxy) else value)


def _sql_params(params: tuple[Any, ...]) -> list[Any]:
    # Python None would become JavaScript undefined, which D1 refuses; SQL NULL is jsnull.
    return [jsnull if param is None else param for param in params]


class D1Database:
    """The Database protocol (streetwise.database) on top of a D1 binding."""

    def __init__(self, binding: Any) -> None:
        self._binding = binding

    def _statement(self, sql: str, params: tuple[Any, ...]) -> Any:
        return self._binding.prepare(sql).bind(*_sql_params(params))

    async def all(self, sql: str, *params: Any) -> list[Row]:
        result = await self._statement(sql, params).all()
        return to_py(result.results) or []

    async def first(self, sql: str, *params: Any) -> Row | None:
        return to_py(await self._statement(sql, params).first())

    async def run(self, sql: str, *params: Any) -> None:
        await self._statement(sql, params).run()


class WorkersAi:
    """The AiRunner protocol (streetwise.triage.types) on top of the Workers AI binding."""

    def __init__(self, binding: Any) -> None:
        self._binding = binding

    async def run(self, model: str, inputs: dict[str, Any]) -> Any:
        return to_py(await self._binding.run(model, to_js(inputs)))


async def web_crypto_pbkdf2(password: bytes, salt: bytes, iterations: int) -> bytes:
    """PBKDF2-HMAC-SHA256 with Web Crypto: the same bytes as hashlib.pbkdf2_hmac,
    which the Workers Python runtime does not have."""
    key = await crypto.subtle.importKey("raw", to_js(password), "PBKDF2", False, to_js(["deriveBits"]))
    params = to_js({"name": "PBKDF2", "hash": "SHA-256", "salt": to_js(salt), "iterations": iterations})
    bits = await crypto.subtle.deriveBits(params, key, 256)
    return bytes(Uint8Array.new(bits).to_py())
