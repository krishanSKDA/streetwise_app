"""Plain request and response objects, so routes never touch the Workers runtime."""

import json
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ApiRequest:
    method: str
    path: str
    query: dict[str, str] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)  # keys in lower case
    body: str = ""
    params: dict[str, str] = field(default_factory=dict)  # from the route pattern


@dataclass
class ApiResponse:
    status: int
    body: Any
    headers: dict[str, str] = field(default_factory=dict)


def ok(body: Any, status: int = 200) -> ApiResponse:
    return ApiResponse(status, body)


class ApiError(Exception):
    """Raised anywhere in a route; turned into {"error", "message", "details"} JSON."""

    def __init__(self, status: int, code: str, message: str, details: list[str] | None = None,
                 headers: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers or {}

    def to_response(self) -> ApiResponse:
        body: dict[str, Any] = {"error": self.code, "message": self.message}
        if self.details:
            body["details"] = self.details
        return ApiResponse(self.status, body, self.headers)


def client_address(request: ApiRequest) -> str:
    return request.headers.get("cf-connecting-ip", "unknown")


def require_json_content_type(request: ApiRequest) -> None:
    """A page on another site can post a form to us, but cannot send application/json
    without a CORS permission this API never gives. With SameSite=Strict cookies, this
    stops cross-site requests from acting as a signed-in staff member."""
    if not request.headers.get("content-type", "").startswith("application/json"):
        raise ApiError(415, "json_required", "Send the body as application/json")


def read_json(request: ApiRequest, max_bytes: int) -> Any:
    if len(request.body.encode()) > max_bytes:
        raise ApiError(413, "payload_too_large", f"Body must be at most {max_bytes} bytes")
    try:
        return json.loads(request.body)
    except json.JSONDecodeError:
        raise ApiError(400, "invalid_json", "Body must be valid JSON") from None


def read_json_object(request: ApiRequest, max_bytes: int) -> dict[str, Any]:
    """A JSON object body; an empty body counts as {}."""
    body = read_json(request, max_bytes) if request.body else {}
    if not isinstance(body, dict):
        raise ApiError(400, "invalid_body", "Body must be a JSON object")
    return body
