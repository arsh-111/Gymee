"""Plane geometry for a gym's outline (ATT-19). Points are (latitude, longitude) in degrees.

Within a few hundred metres the Earth is flat enough: each check projects the points onto
a plane centred on the point being tested (metres east, metres north), which is off by
well under a metre at gym scale, far less than a phone's own GPS error.
"""

import math

Point = tuple[float, float]
EARTH_RADIUS_M = 6_371_000


def _to_metres(point: Point, origin: Point) -> tuple[float, float]:
    metres_per_degree = math.pi * EARTH_RADIUS_M / 180
    east = (point[1] - origin[1]) * metres_per_degree * math.cos(math.radians(origin[0]))
    north = (point[0] - origin[0]) * metres_per_degree
    return east, north


def _segment_distance(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    length2 = dx * dx + dy * dy
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / length2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def is_inside(point: Point, outline: list[Point]) -> bool:
    """Ray casting: a ray from the point crosses the edges an odd number of times when inside."""
    corners = [_to_metres(c, point) for c in outline]
    inside = False
    for (x1, y1), (x2, y2) in zip(corners, corners[1:] + corners[:1], strict=True):
        if (y1 > 0) != (y2 > 0) and x1 + (0 - y1) * (x2 - x1) / (y2 - y1) > 0:
            inside = not inside
    return inside


def distance_to_edge_m(point: Point, outline: list[Point]) -> float:
    """Metres from the point to the nearest edge of the outline."""
    corners = [_to_metres(c, point) for c in outline]
    return min(_segment_distance((0.0, 0.0), a, b) for a, b in zip(corners, corners[1:] + corners[:1], strict=True))


def centre(outline: list[Point]) -> Point:
    """The average of the corners: inside any outline a gym would have, and only used as
    the gym's single position on screens and for gyms without an outline."""
    return sum(p[0] for p in outline) / len(outline), sum(p[1] for p in outline) / len(outline)


def _crosses(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float], d: tuple[float, float]) -> bool:
    def side(p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def outline_problem(
    outline: list[Point], *, min_points: int, max_points: int, max_span_m: float
) -> tuple[str, str] | None:
    """Why this outline cannot be used, as (problem, sentence), or None. The problem is a
    short key the screen translates; the sentence is for logs and API users. It must have min_points to max_points
    corners, real coordinates, corners at least a metre apart, every corner within
    max_span_m of the centre, and edges that never cross (else inside is ambiguous)."""
    if not min_points <= len(outline) <= max_points:
        return "corner_count", f"Add between {min_points} and {max_points} corners."
    if any(not (-90 <= lat <= 90 and -180 <= lon <= 180) for lat, lon in outline):
        return "not_a_position", "A corner is not a real position."
    middle = centre(outline)
    corners = [_to_metres(c, middle) for c in outline]
    if any(math.hypot(*c) > max_span_m for c in corners):
        return "too_wide", f"Every corner must be within {round(max_span_m)} metres of the others' middle."
    count = len(corners)
    for i in range(count):
        if math.dist(corners[i], corners[(i + 1) % count]) < 1:
            return "same_place", "Two corners are in the same place."
    for i in range(count):
        for j in range(i + 2, count):
            if i == 0 and j == count - 1:
                continue  # the first and last edges share a corner
            if _crosses(corners[i], corners[(i + 1) % count], corners[j], corners[(j + 1) % count]):
                return "edges_cross", "The edges cross. Add the corners in order around the building."
    area2 = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(corners, corners[1:] + corners[:1], strict=True))
    if abs(area2) / 2 < 1:
        return "in_a_line", "The corners are in a line. Add corners around the building."
    return None
