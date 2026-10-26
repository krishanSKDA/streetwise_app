"""The 30 day chart (reports and fixes per day, city and zones) and the 7 day forecast."""

import pytest

from streetwise.app import handle
from streetwise.forecast import forecast_zone
from streetwise.web import ApiRequest
from support import SqliteDatabase, make_services, new_report

ZONES = ("Z-01", "Z-02", "Z-03", "Z-04", "Z-05", "Z-06")


async def daily(db: SqliteDatabase, zone: str | None = None):
    query = {"zone": zone} if zone else {}
    return await handle(ApiRequest("GET", "/api/stats/daily", query=query), make_services(db))


async def test_thirty_days_oldest_first_ending_today(db: SqliteDatabase) -> None:
    days = (await daily(db)).body["days"]
    assert len(days) == 30
    assert (days[0]["date"], days[-1]["date"]) == ("2026-09-26", "2026-10-25")
    assert sum(day["reported"] for day in days) > 0 and sum(day["fixed"] for day in days) > 0


async def test_the_zones_add_up_to_the_city(db: SqliteDatabase) -> None:
    city = (await daily(db)).body["days"]
    per_zone = [(await daily(db, zone)).body["days"] for zone in ZONES]
    for index, day in enumerate(city):
        assert day["reported"] == sum(zone[index]["reported"] for zone in per_zone)
        assert day["fixed"] == sum(zone[index]["fixed"] for zone in per_zone)


async def test_a_new_report_counts_today_and_a_rejected_one_does_not(db: SqliteDatabase) -> None:
    before = (await daily(db)).body["days"][-1]["reported"]
    await new_report(db, priority=2)
    await new_report(db, priority=1, kind="not_relevant", text="Please add more buses to my route")
    assert (await daily(db)).body["days"][-1]["reported"] == before + 1


async def test_an_unknown_zone_is_refused(db: SqliteDatabase) -> None:
    assert (await daily(db, "Z-99")).status == 400


def test_the_forecast_is_the_recent_daily_average_times_seven() -> None:
    steady = forecast_zone([2] * 28)
    assert steady == {"expected": 14.0, "last_week": {"predicted": 14.0, "actual": 14, "error": 0.0}}


def test_the_forecast_shows_how_wrong_it_was_last_week() -> None:
    busier_last_week = forecast_zone([1] * 21 + [3] * 7)  # predicted 7, really 21
    assert busier_last_week["last_week"] == {"predicted": 7.0, "actual": 21, "error": 14.0}
    assert busier_last_week["expected"] == round((14 * 1 + 7 * 3) / 21 * 7, 1)


def test_the_forecast_needs_four_weeks_of_days() -> None:
    with pytest.raises(ValueError):
        forecast_zone([1] * 10)


async def test_the_forecast_covers_every_zone_and_leaves_out_today(db: SqliteDatabase) -> None:
    body = (await handle(ApiRequest("GET", "/api/stats/forecast"), make_services(db))).body
    assert (body["from"], body["to"]) == ("2026-09-27", "2026-10-24")  # 28 complete days before 25 Oct
    assert [zone["id"] for zone in body["zones"]] == list(ZONES)
    assert sum(zone["expected"] for zone in body["zones"]) > 0
