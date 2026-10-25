"""A small router: method + path pattern -> handler. "/api/reports/{id}/follow" gives params["id"]."""

import re
from dataclasses import dataclass
from typing import Awaitable, Callable

from streetwise.web import ApiError, ApiRequest, ApiResponse

Handler = Callable[..., Awaitable[ApiResponse]]


@dataclass
class Route:
    method: str
    path: str
    pattern: re.Pattern[str]
    handler: Handler


def compile_path(path: str) -> re.Pattern[str]:
    regex = re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", path)
    return re.compile(f"^{regex}$")


class Router:
    def __init__(self) -> None:
        self._routes: list[Route] = []

    def add(self, method: str, path: str, handler: Handler) -> None:
        self._routes.append(Route(method.upper(), path, compile_path(path), handler))

    @property
    def routes(self) -> list[Route]:
        """For tests: proves every staff and admin route checks the role."""
        return list(self._routes)

    def resolve(self, request: ApiRequest) -> Handler:
        """Finds the handler and fills request.params. 404 for an unknown path,
        405 for a known path with the wrong method."""
        path_exists = False
        for route in self._routes:
            match = route.pattern.match(request.path)
            if not match:
                continue
            path_exists = True
            if route.method == request.method.upper():
                request.params = match.groupdict()
                return route.handler
        if path_exists:
            raise ApiError(405, "method_not_allowed", f"{request.method} is not allowed on {request.path}")
        raise ApiError(404, "not_found", f"No route for {request.path}")
