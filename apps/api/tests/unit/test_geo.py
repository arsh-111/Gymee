"""ATT-19: the plane geometry behind a gym's outline."""

import pytest

from app.core import geo

LAT, LON = 18.52043, 73.85674
M_LAT = 1 / 111_195  # degrees of latitude per metre
M_LON = 1 / 105_433  # degrees of longitude per metre here (cos 18.52°)


def square(half_m: float = 10) -> list[tuple[float, float]]:
    d, e = half_m * M_LAT, half_m * M_LON
    return [(LAT - d, LON - e), (LAT - d, LON + e), (LAT + d, LON + e), (LAT + d, LON - e)]


def at(north_m: float, east_m: float) -> tuple[float, float]:
    return LAT + north_m * M_LAT, LON + east_m * M_LON


def test_a_point_inside_and_outside_a_square() -> None:
    assert geo.is_inside(at(0, 0), square())
    assert geo.is_inside(at(9, -9), square())
    assert not geo.is_inside(at(0, 11), square())


def test_the_notch_of_an_l_shaped_building_is_outside() -> None:
    l_shape = [at(0, 0), at(0, 40), at(20, 40), at(20, 20), at(40, 20), at(40, 0)]
    assert geo.is_inside(at(10, 30), l_shape)
    assert geo.is_inside(at(30, 10), l_shape)
    assert not geo.is_inside(at(30, 30), l_shape)


def test_distance_to_the_nearest_edge_in_metres() -> None:
    assert geo.distance_to_edge_m(at(0, 30), square()) == pytest.approx(20, abs=0.5)
    assert geo.distance_to_edge_m(at(0, 0), square()) == pytest.approx(10, abs=0.5)


def test_the_centre_is_the_middle_of_the_corners() -> None:
    lat, lon = geo.centre(square())
    assert lat == pytest.approx(LAT) and lon == pytest.approx(LON)


def _problem(
    outline: list[tuple[float, float]], max_points: int = 12, max_span_m: float = 500
) -> tuple[str, str] | None:
    return geo.outline_problem(outline, min_points=3, max_points=max_points, max_span_m=max_span_m)


def test_a_good_outline_has_no_problem() -> None:
    assert _problem(square()) is None
    assert _problem([at(0, 0), at(0, 30), at(25, 10)]) is None


@pytest.mark.parametrize(
    ("outline", "key", "expected"),
    [
        ([at(0, 0), at(0, 10)], "corner_count", "between 3 and 12"),
        ([at(i, i * i % 7) for i in range(13)], "corner_count", "between 3 and 12"),
        ([(91.0, 0.0), (0.0, 0.0), (0.0, 1e-4)], "not_a_position", "not a real position"),
        ([at(0, 0), at(0, 10), at(900, 0)], "too_wide", "within 500 metres"),
        ([at(0, 0), at(0, 0.2), at(10, 0)], "same_place", "same place"),
        ([at(0, 0), at(10, 10), at(0, 10), at(10, 0)], "edges_cross", "edges cross"),
        ([at(0, 0), at(0, 10), at(0, 20)], "in_a_line", "in a line"),
    ],
)
def test_outlines_that_cannot_be_used(outline: list[tuple[float, float]], key: str, expected: str) -> None:
    problem = _problem(outline)
    assert problem is not None and problem[0] == key and expected in problem[1]
