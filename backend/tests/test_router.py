import pytest

from streetwise.router import Router
from streetwise.web import ApiError, ApiRequest, ok


async def handler(request, services):
    return ok(request.params)


def test_fills_path_params() -> None:
    router = Router()
    router.add("GET", "/api/reports/{report_id}/follow", handler)
    request = ApiRequest("GET", "/api/reports/r-1/follow")
    assert router.resolve(request) is handler
    assert request.params == {"report_id": "r-1"}


def test_does_not_match_across_slashes() -> None:
    router = Router()
    router.add("GET", "/api/reports/{report_id}", handler)
    with pytest.raises(ApiError) as error:
        router.resolve(ApiRequest("GET", "/api/reports/r-1/extra"))
    assert error.value.status == 404


def test_known_path_with_the_wrong_method_is_405() -> None:
    router = Router()
    router.add("POST", "/api/triage", handler)
    with pytest.raises(ApiError) as error:
        router.resolve(ApiRequest("GET", "/api/triage"))
    assert error.value.status == 405
