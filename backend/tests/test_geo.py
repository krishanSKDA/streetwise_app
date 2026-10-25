from streetwise.geo import find_zone, is_point_in_polygon
from support import load_json

ZONES = [{"id": z["id"], "polygon": z["polygon"]} for z in load_json("seed/zones.json")["zones"]]


def test_finds_the_zone_a_point_falls_inside() -> None:
    assert find_zone(6.9147, 79.873, ZONES)["id"] == "Z-03"  # contract example, Borella
    assert find_zone(6.935, 79.85, ZONES)["id"] == "Z-01"


def test_picks_the_nearest_zone_for_a_point_in_a_gap() -> None:
    # Between Z-02 (east edge 79.862) and Z-03 (west edge 79.868).
    assert find_zone(6.915, 79.863, ZONES)["id"] == "Z-02"
    assert find_zone(6.915, 79.867, ZONES)["id"] == "Z-03"


def test_picks_the_nearest_zone_for_a_point_outside_the_city() -> None:
    assert find_zone(6.95, 79.85, ZONES)["id"] == "Z-01"  # north of Fort
    assert find_zone(6.85, 79.86, ZONES)["id"] == "Z-04"  # south of Wellawatte


def test_puts_every_labelled_report_in_its_labelled_zone() -> None:
    for report in load_json("seed/labelled-reports.json")["reports"]:
        assert find_zone(report["lat"], report["lng"], ZONES)["id"] == report["expected"]["zone"], report["id"]


def test_tells_inside_from_outside() -> None:
    square = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]
    assert is_point_in_polygon((0.5, 0.5), square)
    assert not is_point_in_polygon((1.5, 0.5), square)
