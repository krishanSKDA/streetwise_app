from typing import Any, Literal, Protocol, TypedDict

Route = Literal["publish", "needs_approval", "reject"]
TriagedBy = Literal["model", "rules"]


class TriageRequest(TypedDict):
    id: str
    text: str
    lat: float
    lng: float
    reported_at: str
    photo_url: str | None


class Decision(TypedDict):
    """What the model or the keyword rules decide about a report."""

    type: str
    size: str
    priority: int
    confidence: float
    reason: str


class TriageResult(Decision):
    """The exact shape of the POST /api/triage response (contract/triage.response.schema.json)."""

    id: str
    zone: str
    route: Route
    triaged_by: TriagedBy


class AiRunner(Protocol):
    """The one call we make to Workers AI; narrowed so tests can fake it."""

    async def run(self, model: str, inputs: dict[str, Any]) -> Any: ...
