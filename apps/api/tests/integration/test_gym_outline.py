"""ATT-19: the owner outlines the gym with its corners; location check-in uses the outline."""

import pytest

from app.core.settings import get_settings
from tests.factories import client
from tests.integration.test_attendance import GYM_LAT, GYM_LON, located_gym, member_account, open_app

M_LAT, M_LON = 1 / 111_195, 1 / 105_433


def at(north_m: float, east_m: float, accuracy_m: float = 15) -> dict[str, float]:
    return {"latitude": GYM_LAT + north_m * M_LAT, "longitude": GYM_LON + east_m * M_LON, "accuracy_m": accuracy_m}


# A long, narrow building: 200 m east to west, 20 m deep, its middle at the old position.
LONG_HALL = [[at(n, e)["latitude"], at(n, e)["longitude"]] for n, e in ((-10, -100), (-10, 100), (10, 100), (10, -100))]


def _save(owner_id: object, outline: list[list[float]] | None, radius: int = 50):
    body = {"outline": outline, "checkin_radius_m": radius, "is_location_checkin_on": True}
    return client(owner_id).put("/api/v1/gym/location", json=body)  # type: ignore[arg-type]


def test_the_owner_saves_an_outline_and_its_middle_becomes_the_gym_position() -> None:
    gym = located_gym()
    saved = _save(gym.owner_id, LONG_HALL)
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["location_outline"] == LONG_HALL
    assert body["latitude"] == pytest.approx(GYM_LAT) and body["longitude"] == pytest.approx(GYM_LON)
    assert body["outline_max_points"] == get_settings().GYM_OUTLINE_MAX_POINTS


def test_the_far_end_of_a_long_gym_checks_in_although_it_is_beyond_the_distance_from_the_middle() -> None:
    gym = located_gym()
    _, user_id = member_account(gym)
    assert _save(gym.owner_id, LONG_HALL, radius=50).status_code == 200
    assert open_app(gym, user_id, at(0, 90))["result"] == "checked_in", "90 m from the middle, inside the hall"


def test_just_outside_the_outline_counts_and_further_away_does_not() -> None:
    gym = located_gym()
    _, near_id = member_account(gym)
    _, far_id = member_account(gym)
    assert _save(gym.owner_id, LONG_HALL, radius=50).status_code == 200
    assert open_app(gym, near_id, at(0, 130))["result"] == "checked_in", "30 m past the east wall"
    assert open_app(gym, far_id, at(0, 0 + 160))["result"] == "too_far", "60 m past the east wall"


def test_the_inside_of_an_l_shaped_gym_is_its_own_shape() -> None:
    gym = located_gym()
    _, user_id = member_account(gym)
    l_shape = [
        [at(n, e)["latitude"], at(n, e)["longitude"]]
        for n, e in ((0, 0), (0, 200), (100, 200), (100, 100), (200, 100), (200, 0))
    ]
    assert _save(gym.owner_id, l_shape, radius=50).status_code == 200
    assert open_app(gym, user_id, at(160, 160))["result"] == "too_far", "the notch, 60 m from both inner walls"


def test_removing_the_outline_goes_back_to_the_distance_from_one_position() -> None:
    gym = located_gym()
    _, user_id = member_account(gym)
    assert _save(gym.owner_id, LONG_HALL).status_code == 200
    body = {"latitude": GYM_LAT, "longitude": GYM_LON, "checkin_radius_m": 50, "is_location_checkin_on": True}
    saved = client(gym.owner_id).put("/api/v1/gym/location", json=body).json()
    assert saved["location_outline"] is None
    assert open_app(gym, user_id, at(0, 90))["result"] == "too_far"


@pytest.mark.parametrize(
    ("outline", "words"),
    [
        (LONG_HALL[:2], "between 3 and"),
        ([LONG_HALL[0], LONG_HALL[2], LONG_HALL[1], LONG_HALL[3]], "edges cross"),
        ([LONG_HALL[0], LONG_HALL[1], [GYM_LAT + 0.01, GYM_LON]], "within 500 metres"),
    ],
)
def test_an_outline_that_cannot_work_is_refused_with_the_reason(outline: list[list[float]], words: str) -> None:
    gym = located_gym()
    refused = _save(gym.owner_id, outline)
    assert refused.status_code == 422 and refused.json()["code"] == "invalid_outline"
    assert words in refused.json()["message"]
    assert refused.json()["details"]["problem"] in {"corner_count", "edges_cross", "too_wide"}


def test_the_most_corners_is_a_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    gym = located_gym()
    monkeypatch.setattr(get_settings(), "GYM_OUTLINE_MAX_POINTS", 3)
    assert _save(gym.owner_id, LONG_HALL).json()["code"] == "invalid_outline"


def test_only_the_owner_sets_the_outline() -> None:
    gym = located_gym()
    body = {"outline": LONG_HALL, "checkin_radius_m": 50, "is_location_checkin_on": True}
    assert client(gym.front_desk_id).put("/api/v1/gym/location", json=body).status_code == 403
