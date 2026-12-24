"""Release 2: RFID cards at the entrance (ATT-7)."""

import hashlib
from datetime import timedelta

import pytest

from app.core.clock import clock
from app.core.settings import get_settings
from tests.factories import client
from tests.integration.test_entrance import (
    add_device,
    counted_visits,
    owner_sql,
    paid_member,
    ready_gym,
    scan,
    sync,
    upload,
)

CARD = "0012345678"


@pytest.fixture(autouse=True)
def switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "FEATURE_RFID", True)


def link(gym: object, member_id: str, number: str = CARD) -> dict[str, object]:
    response = client(gym.front_desk_id).put(  # type: ignore[attr-defined]
        f"/api/v1/members/{member_id}/rfid-card", json={"number": number}
    )
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


def test_a_tap_of_a_linked_rfid_card_records_one_visit_by_rfid() -> None:
    gym = ready_gym()
    member_id = paid_member(gym)
    assert link(gym, member_id)["is_linked"] is True
    device, _ = add_device(gym)
    [entry] = [m for m in sync(device)["members"] if m["id"] == member_id]
    # The device checks it offline like a printed card: only the hash, never the number.
    assert hashlib.sha256(f"R1.{CARD}".encode()).hexdigest() in entry["card_hashes"]
    assert CARD not in str(owner_sql("SELECT * FROM member_credentials"))
    [answer] = upload(device, [scan(CARD, clock.now())])
    assert answer["result"] == "saved"
    [visit] = counted_visits(gym, member_id)
    assert visit["method"] == "rfid"


def test_readers_that_type_letters_in_either_case_match_the_same_card() -> None:
    gym = ready_gym()
    member_id = paid_member(gym)
    link(gym, member_id, "04a1b2c3d4")
    device, _ = add_device(gym)
    [answer] = upload(device, [scan("04A1B2C3D4", clock.now())])
    assert answer["result"] == "saved"


def test_a_new_card_replaces_the_old_one_and_a_lost_card_stops_at_once() -> None:
    gym = ready_gym()
    member_id = paid_member(gym)
    link(gym, member_id)
    link(gym, member_id, "0099999999")
    device, _ = add_device(gym)
    now = clock.now()
    results = upload(device, [scan(CARD, now), scan("0099999999", now + timedelta(seconds=5))])
    assert [r["result"] for r in results] == ["flagged", "saved"]
    cancelled = client(gym.front_desk_id).post(f"/api/v1/members/{member_id}/rfid-card/cancel")
    assert cancelled.json() == {"is_linked": False, "linked_at": None}
    [late] = upload(device, [scan("0099999999", now + timedelta(hours=5))])
    assert late["result"] == "flagged"


def test_one_card_belongs_to_one_member_and_bad_reads_are_refused() -> None:
    gym = ready_gym()
    first, second = paid_member(gym), paid_member(gym, "Priya Shah")
    link(gym, first)
    taken = client(gym.front_desk_id).put(f"/api/v1/members/{second}/rfid-card", json={"number": CARD})
    assert taken.status_code == 409 and taken.json()["code"] == "card_in_use"
    garbled = client(gym.front_desk_id).put(f"/api/v1/members/{second}/rfid-card", json={"number": "12 34"})
    assert garbled.status_code == 422 and garbled.json()["code"] == "invalid_rfid"
    # Linking the same card again changes nothing (rule 4).
    link(gym, first)
    assert owner_sql("SELECT count(*) FROM member_credentials WHERE kind = 'rfid'")[0][0] == 1


def test_turning_rfid_off_hides_it_and_its_taps_count_for_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    gym = ready_gym()
    member_id = paid_member(gym)
    link(gym, member_id)
    device, _ = add_device(gym)
    monkeypatch.setattr(get_settings(), "FEATURE_RFID", False)
    refused = client(gym.front_desk_id).put(f"/api/v1/members/{member_id}/rfid-card", json={"number": CARD})
    assert refused.status_code == 409 and refused.json()["code"] == "feature_off"
    [entry] = [m for m in sync(device)["members"] if m["id"] == member_id]
    assert entry["card_hashes"] == []
    [answer] = upload(device, [scan(CARD, clock.now())])
    assert answer["result"] == "flagged"
    assert counted_visits(gym, member_id) == []


def test_an_unlinked_card_can_be_given_to_another_member() -> None:
    gym = ready_gym()
    first, second = paid_member(gym), paid_member(gym, "Priya Shah")
    link(gym, first)
    assert client(gym.front_desk_id).post(f"/api/v1/members/{first}/rfid-card/cancel").status_code == 200
    link(gym, second)
    device, _ = add_device(gym)
    [answer] = upload(device, [scan(CARD, clock.now())])
    assert answer["result"] == "saved"
    assert counted_visits(gym, first) == [] and len(counted_visits(gym, second)) == 1
