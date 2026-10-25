"""Worker entrypoint: converts the Workers request to a plain ApiRequest, runs the app,
and converts the ApiResponse back. Only /api/* reaches here; the rest is static files."""

from urllib.parse import parse_qsl, urlparse

from workers import Response, WorkerEntrypoint

from streetwise.app import handle
from streetwise.cloudflare import D1Database, WorkersAi, web_crypto_pbkdf2
from streetwise.services import Services
from streetwise.web import ApiRequest

BODY_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


async def to_api_request(request) -> ApiRequest:
    url = urlparse(request.url)
    return ApiRequest(
        method=request.method,
        path=url.path,
        query=dict(parse_qsl(url.query)),
        headers={key.lower(): value for key, value in request.headers.items()},
        body=await request.text() if request.method in BODY_METHODS else "",
    )


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        services = Services(db=D1Database(self.env.DB), ai=WorkersAi(self.env.AI), pbkdf2=web_crypto_pbkdf2)
        response = await handle(await to_api_request(request), services)
        return Response.json(response.body, status=response.status, headers=response.headers)
