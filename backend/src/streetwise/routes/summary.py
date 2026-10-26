from datetime import timedelta

from streetwise.db import summaries as store
from streetwise.db.settings import load_settings
from streetwise.db.zones import list_zones
from streetwise.services import Services
from streetwise.summary.facts import build_facts
from streetwise.summary.write import write_summary
from streetwise.web import ApiRequest, ApiResponse, ok

WEEK_DAYS = 7


async def weekly_summary(_: ApiRequest, services: Services) -> ApiResponse:
    """The last 7 complete days in a few sentences, each linked to its reports. Written by
    the first visit of the day and stored, so later visits cost no model call."""
    last_day = services.now().date() - timedelta(days=1)
    first_day = last_day - timedelta(days=WEEK_DAYS - 1)
    period = {"from": first_day.isoformat(), "to": last_day.isoformat()}

    stored = await store.get_summary(services.db, period["to"])
    if stored is None:
        settings = await load_settings(services.db)
        facts = build_facts(
            await store.list_reported_between(services.db, period["from"], period["to"]),
            await store.list_fixed_between(services.db, period["from"], period["to"]),
            {t["key"]: t["label"] for t in settings["report_types"]},
            {z["id"]: z["name"] for z in await list_zones(services.db)},
            period["from"], period["to"],
        )
        sentences, written_by = await write_summary(facts, services.ai, settings["triage"])
        await store.save_summary(services.db, period["to"], sentences, written_by, services.now())
        stored = await store.get_summary(services.db, period["to"])
    return ok({**period, "written_by": stored["written_by"], "sentences": stored["body"]})
