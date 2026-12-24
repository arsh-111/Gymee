"""Phase 3: payments, receipts, renewals, voids, refunds, freezes and export (PAY, MEM-7)."""

import io
from datetime import date, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.clock import clock
from app.core.db import scoped_session
from app.core.errors import AppError
from app.modules.billing import service as billing
from app.modules.members import service as members
from tests.factories import (
    add_member,
    add_role,
    client,
    deliver_messages,
    finish_setup,
    make_gym,
    make_user,
    pay,
    today_iso,
)


def ready_gym():  # type: ignore[no-untyped-def]
    gym = make_gym()
    finish_setup(gym)
    return gym


def member_view(gym: Any, member_id: object) -> dict[str, Any]:
    response = client(gym.front_desk_id).get(f"/api/v1/members/{member_id}")
    result: dict[str, Any] = response.json()
    return result


def import_expired_member(gym: Any, ends_days_ago: int = 10) -> str:
    """A ledger member whose paid period ended `ends_days_ago` days ago."""
    today = date.fromisoformat(today_iso())
    start = (today - timedelta(days=ends_days_ago + 90)).strftime("%d/%m/%Y")
    end = (today - timedelta(days=ends_days_ago)).strftime("%d/%m/%Y")
    csv = f"name,mobile,plan_months,starts_on,ends_on\nOld Member,9811100000,3,{start},{end}\n"
    client(gym.owner_id).post("/api/v1/members/import", files={"file": ("l.csv", csv.encode())})
    return str(client(gym.front_desk_id).get("/api/v1/members").json()["items"][0]["id"])


def test_staff_add_a_member_take_2500_in_cash_and_the_member_is_active_until_three_months_later() -> None:
    gym = ready_gym()
    today = today_iso()
    member = add_member(gym, starts_on=today)
    payment = pay(gym, member["id"], 250_000)
    assert payment["status"] == "confirmed" and payment["receipt_number"] == "IH-0001"
    view = member_view(gym, member["id"])
    assert view["status"] == "active"
    starts = date.fromisoformat(today)
    assert view["current_period"]["ends_on"] == members.period_end(starts, 3).isoformat()
    assert view["current_period"]["balance_paise"] == 0


def test_the_member_receives_a_receipt_on_whatsapp_with_a_working_pdf() -> None:
    gym = ready_gym()
    member = add_member(gym, mobile="+919811122233", starts_on=today_iso())
    pay(gym, member["id"])
    receipt = next(m for m in deliver_messages() if m["template"] == "receipt")
    assert receipt["to"] == "+919811122233"
    params: dict[str, str] = receipt["params"]  # type: ignore[assignment]
    assert params["amount"] == "₹2,500" and params["number"] == "IH-0001"
    path = params["link"].split("://", 1)[-1].split("/", 1)[1]
    pdf = client().get("/" + path)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_sending_the_same_payment_twice_records_it_once() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    first = pay(gym, member["id"], key="same-key-123")
    second = pay(gym, member["id"], key="same-key-123")
    assert first["id"] == second["id"]
    assert len(client(gym.front_desk_id).get(f"/api/v1/members/{member['id']}/payments").json()) == 1


def test_a_reference_number_can_be_used_once() -> None:
    gym = ready_gym()
    one, two = add_member(gym, starts_on=today_iso()), add_member(gym, name="Two", starts_on=today_iso())
    pay(gym, one["id"], method="upi", reference="UPI123456")
    refused = pay(gym, two["id"], method="upi", reference="UPI123456", expect=409)
    assert refused["code"] == "duplicate_reference"


def test_part_payment_keeps_the_balance_and_its_due_date_visible() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    missing = pay(gym, member["id"], 100_000, expect=422)
    assert missing["code"] == "balance_due_required"
    due = (date.fromisoformat(today_iso()) + timedelta(days=10)).isoformat()
    pay(gym, member["id"], 100_000, balance_due_on=due)
    view = member_view(gym, member["id"])
    assert view["status"] == "active"  # B9: a part payment activates by default
    assert (view["current_period"]["balance_paise"], view["current_period"]["balance_due_on"]) == (150_000, due)
    pay(gym, member["id"], 150_000)
    assert member_view(gym, member["id"])["current_period"]["balance_paise"] == 0


def test_the_owner_can_take_a_part_payment_without_activating() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    due = (date.fromisoformat(today_iso()) + timedelta(days=5)).isoformat()
    pay(gym, member["id"], 50_000, as_owner=True, activate=False, balance_due_on=due)
    assert member_view(gym, member["id"])["status"] == "pending_payment"
    # The front desk cannot choose this: their part payments always activate.
    other = add_member(gym, name="Other", starts_on=today_iso())
    pay(gym, other["id"], 50_000, activate=False, balance_due_on=due)
    assert member_view(gym, other["id"])["status"] == "active"


def test_paying_early_extends_from_the_current_end_date() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    pay(gym, member["id"])
    old_end = date.fromisoformat(member_view(gym, member["id"])["current_period"]["ends_on"])
    quote = client(gym.front_desk_id).get(f"/api/v1/members/{member['id']}/payment-quote").json()
    assert quote["kind"] == "renewal" and quote["suggested_starts_on"] == (old_end + timedelta(days=1)).isoformat()
    pay(gym, member["id"])
    period = member_view(gym, member["id"])["current_period"]
    assert period["starts_on"] == (old_end + timedelta(days=1)).isoformat()
    assert period["ends_on"] == members.period_end(old_end + timedelta(days=1), 3).isoformat()


def test_after_expiry_without_visits_the_new_period_starts_on_the_payment_date() -> None:
    gym = ready_gym()
    member_id = import_expired_member(gym)
    assert member_view(gym, member_id)["status"] == "expired"
    pay(gym, member_id)
    view = member_view(gym, member_id)
    assert view["status"] == "active" and view["current_period"]["starts_on"] == today_iso()


def test_after_expiry_with_visits_the_new_period_starts_from_the_old_end_date() -> None:
    gym = ready_gym()
    member_id = import_expired_member(gym, ends_days_ago=10)
    old_end = date.fromisoformat(member_view(gym, member_id)["current_period"]["ends_on"])
    with scoped_session(gym_id=gym.gym_id) as session:
        members.record_visit_day(session, gym.gym_id, UUID(member_id), old_end + timedelta(days=3))
    pay(gym, member_id)
    assert member_view(gym, member_id)["current_period"]["starts_on"] == (old_end + timedelta(days=1)).isoformat()


def test_staff_can_change_the_suggested_start_date_only_with_a_reason() -> None:
    gym = ready_gym()
    member_id = import_expired_member(gym)
    other_day = (date.fromisoformat(today_iso()) - timedelta(days=2)).isoformat()
    assert pay(gym, member_id, starts_on=other_day, expect=422)["code"] == "start_reason_required"
    pay(gym, member_id, starts_on=other_day, start_reason="Paid on Monday, recorded late")
    assert member_view(gym, member_id)["current_period"]["starts_on"] == other_day


def test_paying_again_after_renewing_in_advance_is_flagged_for_the_owner() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    pay(gym, member["id"])
    pay(gym, member["id"])  # renews in advance
    periods_before = len(member_view(gym, member["id"])["periods"])
    flagged = pay(gym, member["id"])
    assert flagged["is_flagged"] is True and flagged["flag_reason"] == "already_renewed"
    assert len(member_view(gym, member["id"])["periods"]) == periods_before


def test_voiding_a_renewal_cancels_it_and_voiding_the_first_payment_returns_to_pending() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    first = pay(gym, member["id"])
    first_end = member_view(gym, member["id"])["current_period"]["ends_on"]
    renewal = pay(gym, member["id"])
    owner = client(gym.owner_id)
    voided = owner.post(f"/api/v1/payments/{renewal['id']}/void", json={"reason": "Entered twice"})
    assert voided.json()["status"] == "voided"
    view = member_view(gym, member["id"])
    assert view["current_period"]["ends_on"] == first_end
    assert owner.post(f"/api/v1/payments/{renewal['id']}/void", json={"reason": "Again"}).status_code == 200
    owner.post(f"/api/v1/payments/{first['id']}/void", json={"reason": "Wrong member"})
    assert member_view(gym, member["id"])["status"] == "pending_payment"
    # The payments are still there, marked voided (rule 3).
    statuses = [p["status"] for p in owner.get(f"/api/v1/members/{member['id']}/payments").json()]
    assert statuses == ["voided", "voided"]


def test_refunds_are_recorded_without_changing_the_payment() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    payment = pay(gym, member["id"])
    owner = client(gym.owner_id)
    path = f"/api/v1/payments/{payment['id']}/refund"
    too_much = owner.post(path, json={"amount_paise": 300_000, "method": "cash", "reason": "Left"})
    assert too_much.status_code == 422
    refunded = owner.post(path, json={"amount_paise": 50_000, "method": "upi", "reason": "Joining fee waived"})
    body = refunded.json()
    assert (body["status"], body["amount_paise"], body["refunded_paise"]) == ("refunded", 250_000, 50_000)
    void = owner.post(f"/api/v1/payments/{payment['id']}/void", json={"reason": "x"})
    assert void.json()["code"] == "already_refunded"


def days_from_today(days: int) -> str:
    return (date.fromisoformat(today_iso()) + timedelta(days=days)).isoformat()


def test_the_quote_asks_for_the_balance_and_for_nothing_once_renewed_in_advance() -> None:
    gym = ready_gym()
    desk = client(gym.front_desk_id)
    part_paid = add_member(gym, starts_on=today_iso())
    pay(gym, part_paid["id"], 100_000, balance_due_on=days_from_today(10))
    quote = desk.get(f"/api/v1/members/{part_paid['id']}/payment-quote").json()
    assert (quote["kind"], quote["amount_paise"]) == ("balance", 150_000)
    renewed = add_member(gym, starts_on=today_iso())
    pay(gym, renewed["id"])
    pay(gym, renewed["id"])  # renews in advance
    quote = desk.get(f"/api/v1/members/{renewed['id']}/payment-quote").json()
    assert (quote["kind"], quote["amount_paise"]) == ("already_renewed", 0)


def test_what_each_member_owes_is_the_first_fee_the_balance_or_the_renewal_fee() -> None:
    gym = ready_gym()
    unpaid = add_member(gym, starts_on=today_iso())
    part_paid = add_member(gym, starts_on=today_iso())
    pay(gym, part_paid["id"], 100_000, balance_due_on=days_from_today(10))
    paid_up = add_member(gym, starts_on=today_iso())
    pay(gym, paid_up["id"])
    renewed = add_member(gym, starts_on=today_iso())
    pay(gym, renewed["id"])
    pay(gym, renewed["id"])
    with scoped_session(gym_id=gym.gym_id) as session:
        owed = billing.amounts_owed(session, gym.gym_id, members.member_snapshots(session, gym.gym_id))
    assert [owed[UUID(str(m["id"]))] for m in (unpaid, part_paid, paid_up, renewed)] == [250_000, 150_000, 250_000, 0]


def test_a_member_opens_their_own_receipt_but_never_someone_elses() -> None:
    gym = ready_gym()
    mine, theirs = add_member(gym, starts_on=today_iso()), add_member(gym, starts_on=today_iso())
    my_payment, their_payment = pay(gym, mine["id"]), pay(gym, theirs["id"])
    deliver_messages()  # the worker stores each receipt's PDF
    user_id = make_user()
    with scoped_session(gym_id=gym.gym_id) as session:
        members.link_account(session, gym_id=gym.gym_id, member_id=UUID(str(mine["id"])), user_id=user_id)
    add_role(gym.gym_id, user_id, "member")
    me = client(user_id, gym.gym_id)
    own = me.get(f"/api/v1/me/invoices/{my_payment['invoice_id']}/pdf")
    assert own.status_code == 200 and own.content.startswith(b"%PDF")
    assert me.get(f"/api/v1/me/invoices/{their_payment['invoice_id']}/pdf").status_code == 404
    assert client(gym.owner_id).get(f"/api/v1/invoices/{uuid4()}/pdf").status_code == 404


def test_a_future_date_a_blank_reason_and_refunding_a_voided_payment_are_refused() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    future = pay(gym, member["id"], paid_on=days_from_today(1), expect=422)
    assert future["code"] == "invalid_paid_on"
    payment = pay(gym, member["id"])
    owner = client(gym.owner_id)
    blank = owner.post(f"/api/v1/payments/{payment['id']}/void", json={"reason": "   "})
    assert blank.status_code == 422 and blank.json()["code"] == "reason_required"
    assert owner.post(f"/api/v1/payments/{payment['id']}/void", json={"reason": "Wrong member"}).status_code == 200
    refund = {"amount_paise": 1000, "method": "cash", "reason": "Left"}
    refused = owner.post(f"/api/v1/payments/{payment['id']}/refund", json=refund)
    assert refused.status_code == 409 and refused.json()["code"] == "already_voided"


def test_paying_more_than_the_fee_is_flagged_and_a_flagged_extra_payment_can_be_voided() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    overpaid = pay(gym, member["id"], 300_000)
    assert (overpaid["is_flagged"], overpaid["flag_reason"]) == (True, "overpaid")
    pay(gym, member["id"])  # renews in advance
    extra = pay(gym, member["id"])
    assert extra["flag_reason"] == "already_renewed"
    voided = client(gym.owner_id).post(f"/api/v1/payments/{extra['id']}/void", json={"reason": "Paid twice"})
    assert voided.status_code == 200 and voided.json()["status"] == "voided"


def test_payment_lists_refuse_a_backwards_or_over_long_range_and_unknown_payments() -> None:
    gym = ready_gym()
    owner = client(gym.owner_id)
    backwards = owner.get("/api/v1/payments", params={"from": today_iso(), "to": days_from_today(-1)})
    over_long = owner.get("/api/v1/payments", params={"from": days_from_today(-400), "to": today_iso()})
    assert [r.json()["code"] for r in (backwards, over_long)] == ["invalid_range", "invalid_range"]
    assert owner.get(f"/api/v1/payments/{uuid4()}").status_code == 404


@pytest.mark.parametrize(
    ("change", "code"), [({"method": "cheque"}, "invalid_method"), ({"amount_paise": 0}, "invalid_amount")]
)
def test_the_service_checks_method_and_amount_even_for_callers_without_the_request_schema(
    change: dict[str, Any], code: str
) -> None:
    # Webhooks and jobs call the service directly, without the API's request checks.
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    request = {"member_id": UUID(str(member["id"])), "amount_paise": 250_000, "method": "cash"}
    request.update(change)
    with scoped_session(gym_id=gym.gym_id) as session, pytest.raises(AppError) as refused:
        billing.record_payment(
            session,
            gym_id=gym.gym_id,
            actor=billing.Actor(gym.front_desk_id, "Desk", is_owner=False),
            request=billing.PaymentRequest(
                **request, paid_on=clock.today_in("Asia/Kolkata"), idempotency_key=str(uuid4())
            ),
        )
    assert refused.value.code == code


def test_payments_can_never_be_edited_or_deleted_in_the_database() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    payment = pay(gym, member["id"])
    for statement in ("UPDATE payments SET amount_paise = 1 WHERE id = :id", "DELETE FROM payments WHERE id = :id"):
        try:
            with scoped_session(gym_id=gym.gym_id) as session:
                session.execute(text(statement), {"id": payment["id"]})
        except DBAPIError as error:
            assert "permission denied" in str(error)
        else:
            raise AssertionError(f"{statement} was allowed")


def test_receipts_show_gst_only_when_the_gym_has_a_gst_number() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    plain = pay(gym, member["id"])
    owner = client(gym.owner_id)
    version = owner.get("/api/v1/gym/settings").json()["version"]
    assert (
        owner.put("/api/v1/gym/settings", json={"version": version, "gst_number": "27AAPFU0939F1ZV"}).status_code == 200
    )
    taxed = pay(gym, member["id"])
    with scoped_session(gym_id=gym.gym_id) as session:
        rows = {
            str(r.payment_id): r
            for r in session.execute(
                text("SELECT payment_id, is_tax_invoice, lines, total_paise, number_text FROM invoices")
            )
        }
    assert rows[plain["id"]].is_tax_invoice is False and len(rows[plain["id"]].lines) == 1
    tax_lines = rows[taxed["id"]].lines
    assert rows[taxed["id"]].is_tax_invoice is True and [line["label"] for line in tax_lines][1:] == [
        "CGST 9%",
        "SGST 9%",
    ]
    assert sum(line["amount_paise"] for line in tax_lines) == 250_000
    assert (rows[plain["id"]].number_text, rows[taxed["id"]].number_text) == ("IH-0001", "IH-0002")


def test_raising_a_fee_keeps_paid_periods_and_receipts_and_the_next_renewal_uses_the_new_fee() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    pay(gym, member["id"])
    owner = client(gym.owner_id)
    plan_id = member["current_period"]["plan_id"]  # type: ignore[index]
    owner.put(f"/api/v1/plans/{plan_id}", json={"length_months": 3, "price_paise": 300_000})
    view = member_view(gym, member["id"])
    assert view["current_period"]["price_paise"] == 250_000
    assert owner.get(f"/api/v1/members/{member['id']}/payments").json()[0]["amount_paise"] == 250_000
    quote = client(gym.front_desk_id).get(f"/api/v1/members/{member['id']}/payment-quote").json()
    assert quote["amount_paise"] == 300_000


def test_front_desk_see_only_todays_collection_and_the_owner_exports_any_range() -> None:
    gym = ready_gym()
    member = add_member(gym, name="Export Me", starts_on=today_iso())
    pay(gym, member["id"])
    desk, owner = client(gym.front_desk_id), client(gym.owner_id)
    today = today_iso()
    listing = desk.get("/api/v1/payments").json()
    assert (listing["count"], listing["collected_paise"]) == (1, 250_000)
    assert desk.get("/api/v1/payments", params={"from": "2026-01-01", "to": today}).status_code == 403
    exported = owner.get("/api/v1/payments/export", params={"from": "2026-01-01", "to": today})
    assert exported.status_code == 200
    sheet = load_workbook(io.BytesIO(exported.content)).active
    assert sheet is not None
    rows = list(sheet.iter_rows(values_only=True))
    assert rows[2][1] == "IH-0001" and rows[2][2] == "Export Me" and float(rows[2][5]) == 2500.0


def test_a_name_that_looks_like_a_formula_is_exported_as_plain_text() -> None:
    gym = ready_gym()
    trap = '=HYPERLINK("https://example.com","Paid")'
    member = add_member(gym, name=trap, starts_on=today_iso())
    pay(gym, member["id"])
    exported = client(gym.owner_id).get("/api/v1/payments/export", params={"from": "2026-01-01", "to": today_iso()})
    sheet = load_workbook(io.BytesIO(exported.content)).active
    assert sheet is not None
    name_cell = sheet["C3"]
    assert name_cell.value == trap and name_cell.data_type == "s", "a spreadsheet must not run what a member typed"


def test_the_owner_freezes_a_membership_and_the_end_date_moves_by_the_days() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    assert (
        client(gym.owner_id)
        .post(f"/api/v1/members/{member['id']}/freeze", json={"starts_on": today_iso(), "days": 5})
        .json()["code"]
        == "not_active"
    )
    pay(gym, member["id"])
    end = date.fromisoformat(member_view(gym, member["id"])["current_period"]["ends_on"])
    frozen = (
        client(gym.owner_id)
        .post(f"/api/v1/members/{member['id']}/freeze", json={"starts_on": today_iso(), "days": 10, "reason": "Travel"})
        .json()
    )
    assert frozen["status"] == "frozen"
    assert frozen["current_period"]["ends_on"] == (end + timedelta(days=10)).isoformat()
    overlap = client(gym.owner_id).post(
        f"/api/v1/members/{member['id']}/freeze", json={"starts_on": today_iso(), "days": 3}
    )
    assert overlap.json()["code"] == "freeze_overlaps"
    too_long = client(gym.owner_id).post(
        f"/api/v1/members/{member['id']}/freeze", json={"starts_on": today_iso(), "days": 400}
    )
    assert too_long.status_code == 422


def test_a_removed_member_cannot_be_charged() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    client(gym.owner_id).post(f"/api/v1/members/{member['id']}/remove", json={})
    assert pay(gym, member["id"], expect=409)["code"] == "member_removed"
