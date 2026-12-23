"""Phase 6: entrance devices, QR codes, printed cards and offline sync (ATT-1 to ATT-14,
MEM-8, AUTH-6). The device side of these tests is in apps/web (outbox and saved list)."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core.clock import clock
from app.main import app
from tests.conftest import OWNER_URL
from tests.factories import GymWorld, add_member, add_role, client, finish_setup, make_gym, make_user, pay
from tests.unit.test_entrance_codes import make_key, sign_code

IST = ZoneInfo("Asia/Kolkata")
WEDNESDAY = date(2026, 12, 23)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    moment = datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST).astimezone(UTC)
    clock.freeze(moment)
    return moment


def ready_gym(code: str = "ironhouse-pune") -> GymWorld:
    at(WEDNESDAY, 10)
    gym = make_gym(code, f"Gym {code}")
    finish_setup(gym)
    return gym


def add_device(gym: GymWorld, name: str = "Entrance phone") -> tuple[TestClient, UUID]:
    response = client(gym.owner_id).post("/api/v1/gym/devices", json={"name": name})
    assert response.status_code == 201, response.text
    body = response.json()
    return TestClient(app, headers={"Authorization": f"Device {body['token']}"}), UUID(body["device"]["id"])


def card_for(gym: GymWorld, member_id: object) -> str:
    response = client(gym.front_desk_id).post(f"/api/v1/members/{member_id}/card")
    assert response.status_code == 200, response.text
    code: str = response.json()["code"]
    return code


def paid_member(gym: GymWorld, name: str = "Rahul Patil") -> str:
    member = add_member(gym, name=name, starts_on=WEDNESDAY.isoformat())
    pay(gym, member["id"])
    return str(member["id"])


def scan(code: str, scanned_at: datetime, scan_id: str | None = None) -> dict[str, str]:
    return {"scan_id": scan_id or str(uuid.uuid4()), "scanned_at": scanned_at.isoformat(), "code": code}


def upload(device: TestClient, scans: list[dict[str, str]]) -> list[dict[str, Any]]:
    response = device.post("/api/v1/sync/scans", json={"scans": scans, "device_time": clock.now().isoformat()})
    assert response.status_code == 200, response.text
    results: list[dict[str, Any]] = response.json()["results"]
    return results


def sync(device: TestClient, cursor: str | None = None) -> dict[str, Any]:
    response = device.get("/api/v1/sync/members", params={"cursor": cursor} if cursor else {})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def counted_visits(gym: GymWorld, member_id: object) -> list[dict[str, Any]]:
    visits = client(gym.front_desk_id).get(f"/api/v1/members/{member_id}/visits").json()["visits"]
    return [v for v in visits if v["is_counted"]]


def owner_sql(sql: str, **params: object) -> Any:
    engine = create_engine(OWNER_URL)
    try:
        with engine.begin() as connection:
            result = connection.execute(text(sql), params)
            return result.all() if result.returns_rows else None
    finally:
        engine.dispose()


def backdate_member_changes(gym: GymWorld, hours: int = 1) -> None:
    """Make every change so far look old, so the next sync shows only new changes."""
    owner_sql(
        "UPDATE members SET sync_changed_at = now() - make_interval(hours => :h) WHERE gym_id = :g",
        h=hours,
        g=gym.gym_id,
    )


def member_with_phone_key(gym: GymWorld) -> tuple[str, UUID, Any, str]:
    """A paid member whose phone registered a QR key. Returns ids, the key and credential."""
    member_id = paid_member(gym)
    user_id = make_user("Rahul Patil")
    owner_sql("UPDATE members SET user_id = :u WHERE id = :m", u=user_id, m=member_id)
    add_role(gym.gym_id, user_id, "member")
    key, public = make_key()
    response = client(user_id, gym.gym_id).put("/api/v1/me/qr-key", json={"public_key": public})
    assert response.status_code == 200, response.text
    return member_id, user_id, key, response.json()["credential_id"].replace("-", "")


# --- Devices (AUTH-6, ATT-13, ATT-14) ------------------------------------------------


def test_the_owner_adds_a_device_and_only_its_token_hash_is_kept() -> None:
    gym = ready_gym()
    response = client(gym.owner_id).post("/api/v1/gym/devices", json={"name": "Entrance phone"})
    token = response.json()["token"]
    stored = owner_sql("SELECT token_hash FROM devices")
    assert len(stored) == 1 and token not in stored[0].token_hash
    listed = client(gym.owner_id).get("/api/v1/gym/devices").json()
    assert [d["name"] for d in listed] == ["Entrance phone"] and "token" not in listed[0]


def test_a_device_reports_its_clock_and_waiting_scans_to_the_owner() -> None:
    gym = ready_gym()
    device, _ = add_device(gym)
    slow_clock = clock.now() - timedelta(minutes=5)
    params: dict[str, str | int] = {"device_time": slow_clock.isoformat(), "pending_scans": 7, "app_version": "1.0.0"}
    body = device.get("/api/v1/sync/members", params=params).json()
    assert body["clock_offset_ms"] == 300_000
    listed = client(gym.owner_id).get("/api/v1/gym/devices").json()[0]
    assert listed["pending_scans"] == 7 and listed["is_clock_wrong"] is True and listed["last_sync_at"]


def test_a_cancelled_device_cannot_sync_or_upload() -> None:
    gym = ready_gym()
    device, device_id = add_device(gym)
    assert client(gym.owner_id).post(f"/api/v1/gym/devices/{device_id}/cancel").json()["status"] == "cancelled"
    # Doing it twice changes nothing.
    assert client(gym.owner_id).post(f"/api/v1/gym/devices/{device_id}/cancel").status_code == 200
    refused = device.get("/api/v1/sync/members")
    assert refused.status_code == 403 and refused.json()["code"] == "device_cancelled"
    assert device.post("/api/v1/sync/scans", json={"scans": []}).json()["code"] == "device_cancelled"


def test_signed_in_people_and_unknown_tokens_cannot_use_device_endpoints() -> None:
    gym = ready_gym()
    assert client(gym.owner_id).get("/api/v1/sync/members").status_code == 401
    stranger = TestClient(app, headers={"Authorization": "Device not-a-real-token"})
    assert stranger.get("/api/v1/sync/members").status_code == 401
    assert stranger.post("/api/v1/sync/scans", json={"scans": []}).status_code == 401


def test_a_device_of_another_gym_sees_none_of_this_gym() -> None:
    gym_a = ready_gym("gym-a")
    member_a = paid_member(gym_a)
    card_a = card_for(gym_a, member_a)
    gym_b = ready_gym("gym-b")
    device_b, _ = add_device(gym_b)
    assert sync(device_b)["members"] == []
    [answer] = upload(device_b, [scan(card_a, clock.now())])
    assert answer["result"] == "flagged" and answer["flag"] == "unknown_code"
    assert counted_visits(gym_a, member_a) == []


# --- Saved member list (ATT-10) ------------------------------------------------------


def test_the_device_downloads_the_whole_list_first_then_only_changes() -> None:
    gym = ready_gym()
    first, second = paid_member(gym, "Asha Rao"), paid_member(gym, "Vikram Shah")
    device, _ = add_device(gym)
    full = sync(device)
    assert full["is_full"] is True and {m["id"] for m in full["members"]} == {first, second}
    backdate_member_changes(gym)
    quiet = sync(device, full["cursor"])
    assert quiet["members"] == [] and quiet["removed"] == []
    pay(gym, second)  # A renewal moves the end date the device shows.
    changed = sync(device, quiet["cursor"])
    assert [m["id"] for m in changed["members"]] == [second] and changed["is_full"] is False


def test_the_saved_list_holds_no_mobile_number_payment_health_answer_or_address() -> None:
    gym = ready_gym()
    paid_member(gym)
    device, _ = add_device(gym)
    [entry] = sync(device)["members"]
    assert set(entry) == {"id", "name", "photo_key", "photo_url", "ends_on", "status", "qr_keys", "card_hashes"}
    assert entry["status"] == "active" and entry["ends_on"] == "2027-03-22"


def test_a_removed_member_and_a_replaced_card_leave_the_device() -> None:
    gym = ready_gym()
    kept, removed = paid_member(gym, "Asha Rao"), paid_member(gym, "Vikram Shah")
    old_card = card_for(gym, kept)
    device, _ = add_device(gym)
    full = sync(device)
    backdate_member_changes(gym)
    new_card = card_for(gym, kept)
    assert client(gym.owner_id).post(f"/api/v1/members/{removed}/remove", json={}).status_code == 200
    changed = sync(device, full["cursor"])
    assert changed["removed"] == [removed]
    [entry] = changed["members"]
    assert len(entry["card_hashes"]) == 1 and old_card not in entry["card_hashes"][0]
    assert entry["card_hashes"] != next(m for m in full["members"] if m["id"] == kept)["card_hashes"]
    assert new_card != old_card


# --- QR codes (ATT-2, ATT-3) ----------------------------------------------------------


def test_a_valid_qr_code_records_one_visit_and_a_scan_ten_minutes_later_adds_none() -> None:
    gym = ready_gym()
    member_id, _, key, credential = member_with_phone_key(gym)
    device, _ = add_device(gym)
    now = clock.now()
    assert upload(device, [scan(sign_code(key, credential, now), now)])[0]["result"] == "saved"
    later = now + timedelta(minutes=10)
    at(WEDNESDAY, 10, 10)
    assert upload(device, [scan(sign_code(key, credential, later), later)])[0]["result"] == "saved"
    visits = counted_visits(gym, member_id)
    assert len(visits) == 1 and visits[0]["method"] == "qr"
    assert visits[0]["recorded_by_name"] == "Entrance phone"


def test_a_screenshot_of_a_qr_code_taken_two_minutes_earlier_is_rejected() -> None:
    gym = ready_gym()
    member_id, _, key, credential = member_with_phone_key(gym)
    device, _ = add_device(gym)
    now = clock.now()
    screenshot = sign_code(key, credential, now - timedelta(minutes=2))
    [answer] = upload(device, [scan(screenshot, now)])
    assert answer == {"scan_id": answer["scan_id"], "result": "flagged", "flag": "code_expired"}
    assert counted_visits(gym, member_id) == []


def test_a_forged_code_is_kept_and_flagged_but_never_counted() -> None:
    gym = ready_gym()
    member_id, _, _, credential = member_with_phone_key(gym)
    other_key, _ = make_key()
    device, _ = add_device(gym)
    now = clock.now()
    [answer] = upload(device, [scan(sign_code(other_key, credential, now), now)])
    assert answer["flag"] == "invalid_code"
    assert counted_visits(gym, member_id) == []


def test_a_new_phone_key_cancels_the_old_one_but_earlier_scans_still_count() -> None:
    gym = ready_gym()
    member_id, user_id, old_key, old_credential = member_with_phone_key(gym)
    device, _ = add_device(gym)
    before = clock.now()
    early_scan = scan(sign_code(old_key, old_credential, before), before)
    at(WEDNESDAY, 10, 5)
    _, public = make_key()
    assert client(user_id, gym.gym_id).put("/api/v1/me/qr-key", json={"public_key": public}).status_code == 200
    after = clock.now()
    late_scan = scan(sign_code(old_key, old_credential, after), after)
    # Uploaded after the new key, as an offline device would.
    results = upload(device, [early_scan, late_scan])
    assert [r["result"] for r in results] == ["saved", "flagged"]
    assert results[1]["flag"] == "credential_cancelled"
    assert len(counted_visits(gym, member_id)) == 1


def test_the_member_sees_whether_their_phone_key_is_the_active_one() -> None:
    gym = ready_gym()
    _, user_id, _, credential = member_with_phone_key(gym)
    body = client(user_id, gym.gym_id).get("/api/v1/me/qr-key").json()
    assert body["credential_id"].replace("-", "") == credential
    assert body["refresh_seconds"] == 30 and body["max_age_seconds"] == 60
    bad = client(user_id, gym.gym_id).put("/api/v1/me/qr-key", json={"public_key": "x" * 87})
    assert bad.status_code == 422 and bad.json()["code"] == "invalid_public_key"


# --- Printed cards (MEM-8) -----------------------------------------------------------


def test_a_replaced_card_stops_working_at_once_and_its_scan_is_kept_and_flagged() -> None:
    gym = ready_gym()
    member_id = paid_member(gym)
    old_card = card_for(gym, member_id)
    new_card = card_for(gym, member_id)
    device, _ = add_device(gym)
    now = clock.now()
    results = upload(device, [scan(old_card, now), scan(new_card, now + timedelta(seconds=5))])
    assert [r["result"] for r in results] == ["flagged", "saved"]
    flagged = client(gym.owner_id).get("/api/v1/scans/flagged").json()
    assert [(f["flag"], f["member_name"]) for f in flagged] == [("credential_cancelled", "Rahul Patil")]
    assert owner_sql("SELECT count(*) FROM scans")[0][0] == 2


def test_a_scan_of_a_member_removed_while_the_device_was_offline_is_kept_and_flagged() -> None:
    gym = ready_gym()
    member_id = paid_member(gym)
    card = card_for(gym, member_id)
    device, _ = add_device(gym)
    assert client(gym.owner_id).post(f"/api/v1/members/{member_id}/remove", json={}).status_code == 200
    [answer] = upload(device, [scan(card, clock.now())])
    assert answer["flag"] == "member_removed"
    assert client(gym.front_desk_id).post(f"/api/v1/members/{member_id}/card").status_code == 409


def test_a_new_member_not_yet_on_the_device_is_matched_by_the_server() -> None:
    gym = ready_gym()
    device, _ = add_device(gym)
    assert sync(device)["members"] == []
    member_id = paid_member(gym)
    card = card_for(gym, member_id)
    assert upload(device, [scan(card, clock.now())])[0]["result"] == "saved"
    assert len(counted_visits(gym, member_id)) == 1


# --- Upload safety (ATT-5, ATT-11) ---------------------------------------------------


def test_uploading_the_same_scan_any_number_of_times_creates_one_record() -> None:
    gym = ready_gym()
    member_id = paid_member(gym)
    card = card_for(gym, member_id)
    device, _ = add_device(gym)
    same = scan(card, clock.now())
    answers = [upload(device, [same])[0]["result"] for _ in range(3)]
    assert answers == ["saved", "duplicate", "duplicate"]
    assert owner_sql("SELECT count(*) FROM scans")[0][0] == 1


def test_the_internet_is_cut_halfway_through_an_upload_of_300_scans_and_the_server_holds_exactly_300() -> None:
    gym = ready_gym()
    cards = [card_for(gym, paid_member(gym, f"Member {n}")) for n in range(30)]
    device, _ = add_device(gym)
    start = clock.now() - timedelta(hours=6)
    waiting = [scan(cards[n % 30], start + timedelta(minutes=n)) for n in range(300)]
    upload(device, waiting[:100])
    upload(device, waiting[100:200])  # Saved by the server, but the answer never arrived.
    # The device still holds 101-300 and sends them again once the internet returns.
    results = upload(device, waiting[100:200]) + upload(device, waiting[200:300])
    assert {r["result"] for r in results[:100]} == {"duplicate"}
    assert {r["result"] for r in results[100:]} == {"saved"}
    assert owner_sql("SELECT count(*) FROM scans WHERE client_key LIKE 'device:%'")[0][0] == 300


def test_more_than_100_scans_in_one_upload_is_refused() -> None:
    gym = ready_gym()
    device, _ = add_device(gym)
    scans = [scan("C1.aaaaaaaaaaaaaaaaaaaaaa", clock.now()) for _ in range(101)]
    assert device.post("/api/v1/sync/scans", json={"scans": scans}).status_code == 422


def test_two_offline_devices_scan_the_same_member_five_minutes_apart_and_the_member_has_one_visit() -> None:
    gym = ready_gym()
    member_id = paid_member(gym)
    card = card_for(gym, member_id)
    first, _ = add_device(gym, "Front door")
    second, _ = add_device(gym, "Back door")
    seen = clock.now() - timedelta(hours=1)
    # The later scan arrives first: the server goes by scan time, not arrival time.
    upload(second, [scan(card, seen + timedelta(minutes=5))])
    upload(first, [scan(card, seen)])
    visits = counted_visits(gym, member_id)
    assert len(visits) == 1
    assert datetime.fromisoformat(visits[0]["started_at"]) == seen


def test_a_member_pays_while_the_device_is_offline_and_after_syncing_both_show_active() -> None:
    at(WEDNESDAY, 10)
    gym = make_gym()
    finish_setup(gym)
    start = (WEDNESDAY - timedelta(days=95)).strftime("%d/%m/%Y")
    end = (WEDNESDAY - timedelta(days=5)).strftime("%d/%m/%Y")
    csv = f"name,mobile,plan_months,starts_on,ends_on\nOld Member,9811100000,3,{start},{end}\n"
    client(gym.owner_id).post("/api/v1/members/import", files={"file": ("l.csv", csv.encode())})
    member_id = client(gym.front_desk_id).get("/api/v1/members").json()["items"][0]["id"]
    card = card_for(gym, member_id)
    device, _ = add_device(gym)
    full = sync(device)
    assert full["members"][0]["status"] == "expired"
    offline_scan = scan(card, clock.now())  # The device shows Expired and stores the scan.
    pay(gym, member_id)  # Meanwhile the member pays at the desk.
    upload(device, [offline_scan])
    [visit] = counted_visits(gym, member_id)
    assert visit["member_status"] == "active"
    assert sync(device, full["cursor"])["members"][0]["status"] == "active"


def test_a_device_clock_far_ahead_is_flagged() -> None:
    gym = ready_gym()
    member_id = paid_member(gym)
    card = card_for(gym, member_id)
    device, _ = add_device(gym)
    [answer] = upload(device, [scan(card, clock.now() + timedelta(hours=3))])
    assert answer["flag"] == "clock_wrong"
    assert counted_visits(gym, member_id) == []
