"""Zone lookup: the zone a point falls in, or the nearest one when it falls in a gap.

Points and polygons are (lng, lat). Distances are planar, with longitude scaled by
cos(latitude): accurate enough at city scale and simple to reason about.
"""

import math
from typing import Sequence, TypedDict

Point = Sequence[float]


class ZoneShape(TypedDict):
    id: str
    polygon: list[list[float]]


def is_point_in_polygon(point: Point, polygon: Sequence[Point]) -> bool:
    x, y = point
    inside = False
    j = len(polygon) - 1
    for i in range(len(polygon)):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _distance_to_segment(p: Point, a: Point, b: Point, lng_scale: float) -> float:
    px, py = p[0] * lng_scale, p[1]
    ax, ay = a[0] * lng_scale, a[1]
    bx, by = b[0] * lng_scale, b[1]
    dx, dy = bx - ax, by - ay
    length_squared = dx * dx + dy * dy
    t = 0.0 if length_squared == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_squared))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def distance_to_polygon(point: Point, polygon: Sequence[Point]) -> float:
    if is_point_in_polygon(point, polygon):
        return 0.0
    lng_scale = math.cos(math.radians(point[1]))
    return min(
        _distance_to_segment(point, polygon[i - 1], polygon[i], lng_scale) for i in range(len(polygon))
    )


def find_zone[Z: ZoneShape](lat: float, lng: float, zones: Sequence[Z]) -> Z:
    if not zones:
        raise ValueError("no zones configured")
    point = (lng, lat)
    return min(zones, key=lambda zone: distance_to_polygon(point, zone["polygon"]))
