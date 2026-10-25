import time
from dataclasses import dataclass, field
from typing import Callable, Sequence

from streetwise.geo import ZoneShape, find_zone
from streetwise.log import log
from streetwise.settings import Settings
from streetwise.triage.model import ModelCall, ask_model
from streetwise.triage.route import decide_route
from streetwise.triage.rules import classify_by_rules
from streetwise.triage.types import AiRunner, Decision, TriagedBy, TriageRequest, TriageResult

# The contract allows 10 s. Model attempts must finish inside this budget, leaving
# room for a Python cold start (before this clock starts), the database reads, the
# rules fallback and the network.
TRIAGE_BUDGET_SECONDS = 7.5


@dataclass
class TriageContext:
    ai: AiRunner
    settings: Settings
    zones: Sequence[ZoneShape]
    clock: Callable[[], float] = field(default=time.monotonic)


async def _decide(text: str, ctx: TriageContext) -> tuple[Decision, TriagedBy]:
    settings = ctx.settings
    if settings["triage"]["model_enabled"]:
        decision = await ask_model(text, ModelCall(
            ai=ctx.ai,
            settings=settings["triage"],
            types=settings["report_types"],
            sizes=settings["sizes"],
            deadline=ctx.clock() + TRIAGE_BUDGET_SECONDS,
            clock=ctx.clock,
        ))
        if decision is not None:
            return decision, "model"
        log("triage_fallback_to_rules", reason="model_unavailable_or_invalid")
    return classify_by_rules(text), "rules"


async def triage_report(request: TriageRequest, ctx: TriageContext) -> TriageResult:
    zone = find_zone(request["lat"], request["lng"], ctx.zones)
    decision, triaged_by = await _decide(request["text"], ctx)
    return {
        "id": request["id"],
        "type": decision["type"],
        "size": decision["size"],
        "priority": decision["priority"],
        "zone": zone["id"],
        "confidence": decision["confidence"],
        "reason": decision["reason"],
        "route": decide_route(decision, ctx.settings["rules"]),
        "triaged_by": triaged_by,
    }
