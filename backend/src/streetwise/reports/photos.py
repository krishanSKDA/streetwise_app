"""Photo checks and storage layout. Photos arrive as data URLs ("data:image/jpeg;base64,...").

The file type is decided by the first bytes of the file, not by what the browser claims.
The whole photo is never decoded: the size comes from the base64 length, so a large
upload costs little CPU.
"""

import base64
import binascii
import re
from dataclasses import dataclass

MAX_PHOTO_BYTES = 5 * 1024 * 1024
CHUNK_CHARS = 1_000_000  # one D1 row holds about 2 MB; stay well under it

DATA_URL_PREFIX = re.compile(r"^data:image/(jpeg|jpg|png);base64,")
BASE64_BODY = re.compile(r"^[A-Za-z0-9+/]+={0,2}$")
SIGNATURES = {"image/jpeg": b"\xff\xd8\xff", "image/png": b"\x89PNG\r\n\x1a\n"}


@dataclass(frozen=True)
class Photo:
    mime: str
    base64: str

    def data_url(self) -> str:
        return f"data:{self.mime};base64,{self.base64}"


def decoded_size(data: str) -> int:
    padding = len(data) - len(data.rstrip("="))
    return len(data) * 3 // 4 - padding


def _detect_type(data: str) -> str | None:
    head = base64.b64decode(data[:16], validate=True)
    return next((mime for mime, signature in SIGNATURES.items() if head.startswith(signature)), None)


def parse_photo(value: object) -> tuple[Photo | None, str | None]:
    """Returns (photo, None) or (None, message for the citizen)."""
    wrong_type = "The photo must be a JPG or PNG image"
    if not isinstance(value, str):
        return None, wrong_type
    prefix = DATA_URL_PREFIX.match(value[:40])
    if not prefix:
        return None, wrong_type
    data = value[prefix.end():]
    if len(data) % 4 != 0 or not data.isascii() or not BASE64_BODY.match(data):
        return None, "The photo could not be read; please choose it again"
    if decoded_size(data) > MAX_PHOTO_BYTES:
        return None, "The photo must be at most 5 MB"
    try:
        mime = _detect_type(data)
    except (binascii.Error, ValueError):
        mime = None
    if mime is None:
        return None, wrong_type
    return Photo(mime=mime, base64=data), None


def split_chunks(data: str, size: int = CHUNK_CHARS) -> list[str]:
    return [data[start:start + size] for start in range(0, len(data), size)]
