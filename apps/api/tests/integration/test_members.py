"""Phase 2: members (MEM-1, MEM-2, MEM-5, MEM-6, MEM-9 to MEM-11, USR-2)."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.core.clock import clock
from app.core.db import scoped_session
from app.modules.members import service as members
from tests.factories import (
    add_member,
    client,
    deliver_messages,
    finish_setup,
    latest_code,
    make_gym,
    make_user,
    next_mobile,
    pay,
    today_iso,
    user_mobile,
)


def ready_gym():  # type: ignore[no-untyped-def]
    gym = make_gym()
    finish_setup(gym)
    return gym


def test_staff_add_a_member_with_name_mobile_plan_and_start_date() -> None:
    gym = ready_gym()
    member = add_member(gym, name="Rahul Patil", mobile="98765 43210", starts_on="2026-12-23")
    assert member["mobile"] == "+919876543210"
    period = member["current_period"]
    assert period["starts_on"] == "2026-12-23" and period["ends_on"] == "2027-03-22"  # type: ignore[index]
    assert period["price_paise"] == 250_000  # type: ignore[index]
    # Not paid yet: the first payment activates the membership (phase 3).
    assert member["status"] == "pending_payment"
    assert member["has_account"] is False and member["is_profile_complete"] is False


def test_adding_the_same_number_twice_points_to_the_existing_member() -> None:
    gym = ready_gym()
    first = add_member(gym, mobile="+919876543210")
    plan_id = first["current_period"]["plan_id"]  # type: ignore[index]
    body = {"name": "Again", "mobile": "9876543210", "plan_id": plan_id, "starts_on": "2026-12-23"}
    again = client(gym.front_desk_id).post("/api/v1/members", json=body)
    assert again.status_code == 409
    assert again.json()["details"]["member_id"] == first["id"]


def test_a_new_number_gets_a_sign_up_link_and_an_existing_account_gets_a_request() -> None:
    gym = ready_gym()
    new_number = next_mobile()
    add_member(gym, mobile=new_number)
    existing = make_user("Has Account")
    add_member(gym, name="Has Account", mobile=user_mobile(existing))
    messages = deliver_messages()
    templates = {m["to"]: m["template"] for m in messages}
    assert templates[new_number] == "member_signup_link"
    assert templates[user_mobile(existing)] == "member_invitation"


def test_accepting_the_invitation_links_the_account_and_the_member_completes_their_profile() -> None:
    gym = ready_gym()
    mobile = next_mobile()
    member = add_member(gym, mobile=mobile)
    link = next(m for m in deliver_messages() if m["to"] == mobile)["params"]["link"]  # type: ignore[index]
    token = str(link).rsplit("/", 1)[-1]
    anyone = client()
    assert anyone.post(f"/api/v1/invitations/{token}/send-code").status_code == 202
    accepted = anyone.post(f"/api/v1/invitations/{token}/accept", json={"code": latest_code(mobile)})
    assert accepted.status_code == 200, accepted.text
    desk = client(gym.front_desk_id)
    assert desk.get(f"/api/v1/members/{member['id']}").json()["has_account"] is True

    profile = {
        "date_of_birth": "1995-04-02",
        "emergency_name": "Asha",
        "emergency_mobile": "9822222222",
        "accepted_notice": True,
    }
    assert anyone.get("/api/v1/me/member-profile").json()["is_profile_complete"] is False
    assert anyone.put("/api/v1/me/member-profile", json=profile).status_code == 200
    assert anyone.get("/api/v1/me/member-profile").json()["is_profile_complete"] is True
    assert desk.get(f"/api/v1/members/{member['id']}").json()["is_profile_complete"] is True


def test_an_under_18_member_needs_a_parent_to_agree() -> None:
    gym = ready_gym()
    user = make_user("Young")
    member = add_member(gym, mobile=user_mobile(user))
    from tests.factories import add_role

    add_role(gym.gym_id, user, "member")
    with scoped_session(gym_id=gym.gym_id) as session:
        members.link_account(session, gym_id=gym.gym_id, member_id=member["id"], user_id=user)  # type: ignore[arg-type]
    body = {
        "date_of_birth": "2012-01-01",
        "emergency_name": "Mum",
        "emergency_mobile": "9822222222",
        "accepted_notice": True,
    }
    refused = client(user, gym.gym_id).put("/api/v1/me/member-profile", json=body)
    assert refused.json()["code"] == "parent_consent_required"
    ok = client(user, gym.gym_id).put("/api/v1/me/member-profile", json={**body, "parent_name": "Mum"})
    assert ok.status_code == 200


def test_search_by_name_or_mobile_and_page_through_results() -> None:
    gym = ready_gym()
    for i in range(5):
        add_member(gym, name=f"Member {i}", mobile=f"+9198000000{i}1")
    add_member(gym, name="Zara Khan", mobile="+919812345678")
    desk = client(gym.front_desk_id)
    assert [m["name"] for m in desk.get("/api/v1/members", params={"q": "zara"}).json()["items"]] == ["Zara Khan"]
    assert [m["name"] for m in desk.get("/api/v1/members", params={"q": "12345"}).json()["items"]] == ["Zara Khan"]
    first = desk.get("/api/v1/members", params={"limit": 4}).json()
    assert len(first["items"]) == 4 and first["next_cursor"]
    second = desk.get("/api/v1/members", params={"limit": 4, "cursor": first["next_cursor"]}).json()
    names = [m["name"] for m in first["items"] + second["items"]]
    assert names == sorted(names) and len(set(names)) == 6 and second["next_cursor"] is None


def test_filter_by_status() -> None:
    gym = ready_gym()
    add_member(gym, name="Pending One")
    desk = client(gym.front_desk_id)
    assert len(desk.get("/api/v1/members", params={"status": "pending_payment"}).json()["items"]) == 1
    assert desk.get("/api/v1/members", params={"status": "active"}).json()["items"] == []
    assert desk.get("/api/v1/members", params={"status": "nonsense"}).status_code == 422


def test_removing_hides_the_member_and_only_the_owner_can_restore() -> None:
    gym = ready_gym()
    member = add_member(gym)
    owner, desk = client(gym.owner_id), client(gym.front_desk_id)
    assert desk.post(f"/api/v1/members/{member['id']}/remove", json={}).status_code == 403
    assert owner.post(f"/api/v1/members/{member['id']}/remove", json={"reason": "Moved"}).json()["status"] == "removed"
    assert desk.get("/api/v1/members").json()["items"] == []
    assert len(desk.get("/api/v1/members", params={"status": "removed"}).json()["items"]) == 1
    # Removing twice changes nothing.
    assert owner.post(f"/api/v1/members/{member['id']}/remove", json={}).status_code == 200
    assert owner.post(f"/api/v1/members/{member['id']}/restore").json()["status"] == "pending_payment"
    assert len(desk.get("/api/v1/members").json()["items"]) == 1


def test_the_owner_restores_a_removed_member_with_their_payments_and_visits_intact() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    pay(gym, member["id"])
    owner, desk = client(gym.owner_id), client(gym.front_desk_id)
    visit = desk.post(
        "/api/v1/visits/manual", json={"member_id": member["id"]}, headers={"Idempotency-Key": str(uuid4())}
    )
    assert visit.status_code < 300, visit.text
    assert owner.post(f"/api/v1/members/{member['id']}/remove", json={"reason": "Moved"}).status_code == 200
    assert owner.post(f"/api/v1/members/{member['id']}/restore").json()["status"] == "active"
    assert len(owner.get(f"/api/v1/members/{member['id']}/payments").json()) == 1
    assert len(desk.get(f"/api/v1/members/{member['id']}/visits").json()["visits"]) == 1


def test_only_an_expired_member_can_be_marked_as_left() -> None:
    gym = ready_gym()
    member = add_member(gym)
    refused = client(gym.front_desk_id).post(f"/api/v1/members/{member['id']}/mark-left")
    assert refused.status_code == 409 and refused.json()["code"] == "not_expired"


def test_two_staff_editing_a_member_at_once_the_second_is_refused() -> None:
    gym = ready_gym()
    member = add_member(gym)
    desk = client(gym.front_desk_id)
    path = f"/api/v1/members/{member['id']}"
    assert desk.put(path, json={"version": member["version"], "name": "First"}).status_code == 200
    stale = desk.put(path, json={"version": member["version"], "name": "Second"})
    assert stale.status_code == 409 and stale.json()["code"] == "stale_version"
    assert desk.get(path).json()["name"] == "First"


def test_a_photo_is_stored_without_its_hidden_data_and_opened_by_an_expiring_link() -> None:
    import io

    from PIL import Image

    gym = ready_gym()
    member = add_member(gym)
    buffer = io.BytesIO()
    Image.new("RGB", (1200, 900), "red").save(buffer, format="JPEG", exif=b"Exif\x00\x00GPS")
    desk = client(gym.front_desk_id)
    saved = desk.post(f"/api/v1/members/{member['id']}/photo", files={"photo": ("p.jpg", buffer.getvalue())})
    assert saved.status_code == 200, saved.text
    url = saved.json()["photo_url"]
    assert saved.headers["cache-control"] == "no-store", "answers with personal data are never cached"
    assert saved.headers["x-content-type-options"] == "nosniff"
    picture = client().get(url)
    assert picture.status_code == 200
    assert picture.headers["cache-control"] == "private, max-age=600", "a signed link keeps its own caching"
    stored = Image.open(io.BytesIO(picture.content))
    assert max(stored.size) <= 480 and "exif" not in stored.info
    assert client().get(url[:-1] + ("0" if url[-1] != "0" else "1")).status_code == 404
    bad = desk.post(f"/api/v1/members/{member['id']}/photo", files={"photo": ("x.jpg", b"not a picture")})
    assert bad.status_code == 422


def test_import_shows_errors_first_then_saves_and_importing_again_adds_nothing() -> None:
    gym = ready_gym()
    owner = client(gym.owner_id)
    bad = (
        "name,mobile,plan_months,starts_on,ends_on,balance_rupees\n"
        "Anil,9800011111,3,01/10/2026,,\n"
        ",98000,5,32/13/2026,,abc\n"
    )
    check = owner.post("/api/v1/members/import/check", files={"file": ("ledger.csv", bad.encode())}).json()
    assert check["total"] == 2 and check["ready"] == 1
    assert check["errors"][0]["line"] == 3 and len(check["errors"][0]["messages"]) == 5
    refused = owner.post("/api/v1/members/import", files={"file": ("ledger.csv", bad.encode())})
    assert refused.status_code == 422 and refused.json()["code"] == "import_has_errors"
    assert client(gym.front_desk_id).get("/api/v1/members").json()["items"] == []

    good = (
        "Name,Mobile,Plan Months,Starts On,Ends On,Balance Rupees\n"
        "Anil,9800011111,3,01/10/2026,,\n"
        "Sunita,9800022222,3,2026-11-15,2027-02-20,500.50\n"
    )
    assert owner.post("/api/v1/members/import", files={"file": ("l.csv", good.encode())}).json() == {
        "added": 2,
        "skipped": 0,
    }
    again = owner.post("/api/v1/members/import", files={"file": ("l.csv", good.encode())}).json()
    assert again == {"added": 0, "skipped": 2}
    rows = client(gym.front_desk_id).get("/api/v1/members", params={"q": "Sunita"}).json()["items"]
    assert rows[0]["ends_on"] == "2027-02-20" and rows[0]["balance_paise"] == 50_050
    assert rows[0]["status"] in ("active", "due_soon")


def test_a_spreadsheet_that_unpacks_into_huge_numbers_of_rows_is_refused_not_cut_short() -> None:
    import io

    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.append(["name", "mobile", "plan_months", "starts_on", "ends_on", "balance_rupees"])
    sheet.cell(row=1_000_000, column=16_384, value="Last")  # a tiny file that reads as 16 billion cells
    data = io.BytesIO()
    book.save(data)
    assert len(data.getvalue()) < 20_000
    owner = client(ready_gym().owner_id)
    refused = owner.post("/api/v1/members/import/check", files={"file": ("ledger.xlsx", data.getvalue())})
    assert refused.status_code == 422 and refused.json()["code"] == "too_many_rows"


def test_the_owner_imports_200_ledger_entries_and_corrects_the_rows_with_errors() -> None:
    gym = ready_gym()
    owner = client(gym.owner_id)
    header = "name,mobile,plan_months,starts_on,ends_on,balance_rupees\n"
    rows = [f"Ledger {n},98300{n:05d},3,01/10/2026,," for n in range(200)]
    broken = [7, 50, 99, 150, 199]
    with_errors = [f"Ledger {n},98300{n:05d},5,31/02/2026,," if n in broken else row for n, row in enumerate(rows)]
    first_try = (header + "\n".join(with_errors)).encode()
    check = owner.post("/api/v1/members/import/check", files={"file": ("ledger.csv", first_try)}).json()
    assert (check["total"], check["ready"]) == (200, 195)
    assert [e["line"] for e in check["errors"]] == [n + 2 for n in broken]  # line 1 is the header
    refused = owner.post("/api/v1/members/import", files={"file": ("ledger.csv", first_try)})
    assert refused.status_code == 422, "nothing is saved while rows need fixing"
    corrected = (header + "\n".join(rows)).encode()
    saved = owner.post("/api/v1/members/import", files={"file": ("ledger.csv", corrected)})
    assert saved.json() == {"added": 200, "skipped": 0}


def test_imported_members_get_no_messages_until_staff_send_the_link() -> None:
    gym = ready_gym()
    csv = "name,mobile,plan_months,starts_on\nAnil,9800011111,3,01/12/2026\n"
    client(gym.owner_id).post("/api/v1/members/import", files={"file": ("l.csv", csv.encode())})
    assert not [m for m in deliver_messages() if m["to"] == "+919800011111"]
    member_id = client(gym.front_desk_id).get("/api/v1/members").json()["items"][0]["id"]
    sent = client(gym.front_desk_id).post(f"/api/v1/members/{member_id}/invitation")
    assert sent.json() == {"is_sent": True}
    assert [m for m in deliver_messages() if m["to"] == "+919800011111"]


def test_status_turns_expired_then_inactive_and_marking_left_makes_inactive() -> None:
    gym = ready_gym()
    csv = "name,mobile,plan_months,starts_on,ends_on\nAnil,9800011111,3,01/09/2026,30/11/2026\n"
    client(gym.owner_id).post("/api/v1/members/import", files={"file": ("l.csv", csv.encode())})
    desk = client(gym.front_desk_id)
    member_id = desk.get("/api/v1/members").json()["items"][0]["id"]
    try:
        clock.freeze(datetime(2027, 1, 5, 6, 0, tzinfo=UTC))
        # 36 days after the end date with no visit. Read through the service: a frozen
        # clock this far ahead would expire the 15-minute sign-in.
        with scoped_session(gym_id=gym.gym_id) as session:
            assert members.member_detail(session, gym.gym_id, UUID(member_id))["status"] == "inactive"
    finally:
        clock.unfreeze()
    try:
        clock.freeze(datetime(2026, 12, 10, 6, 0, tzinfo=UTC))
        assert desk.get(f"/api/v1/members/{member_id}").json()["status"] == "expired"
        assert desk.post(f"/api/v1/members/{member_id}/mark-left").json()["status"] == "inactive"
    finally:
        clock.unfreeze()
