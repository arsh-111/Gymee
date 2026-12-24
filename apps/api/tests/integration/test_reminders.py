"""Phase 4: reminders, sending hours, delivery status, call list, opt-out (MSG-1 to MSG-5, MSG-7)."""

import hashlib
import hmac
import json
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.core.clock import clock
from app.core.db import scoped_session
from app.core.settings import get_settings
from app.modules.attendance import service as attendance
from app.modules.billing import service as billing
from app.modules.members import service as members
from app.modules.reminders import service as reminders
from tests.factories import (
    GymWorld,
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

IST = ZoneInfo("Asia/Kolkata")


def ready_gym() -> GymWorld:
    gym = make_gym()
    finish_setup(gym)
    return gym


def member_ending_in(gym: GymWorld, days: int, mobile: str | None = None) -> tuple[UUID, date]:
    """A paid 3-month member whose period ends `days` from today, or a day or two later
    where month lengths skip it. Returns the real end date."""
    today = date.fromisoformat(today_iso())
    target = today + timedelta(days=days)
    start = target - timedelta(days=100)
    while members.period_end(start, 3) < target:
        start += timedelta(days=1)
    member = add_member(gym, mobile=mobile, starts_on=start.isoformat())
    pay(gym, member["id"])
    deliver_messages()  # Send the receipt now so it is not mixed up with reminders.
    return UUID(str(member["id"])), members.period_end(start, 3)


def at(day: date, hour: int, minute: int = 0) -> None:
    """Freeze the clock at a time in India. Services only after this: the sign-in expires."""
    clock.freeze(datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST).astimezone(UTC))


def send(gym: GymWorld) -> list[dict[str, Any]]:
    reminders.send_due_reminders(gym.gym_id)
    return [m for m in deliver_messages() if str(m["template"]).startswith("reminder_")]


def renew(gym: GymWorld, member_id: UUID, key: str) -> None:
    with scoped_session(gym_id=gym.gym_id) as session:
        billing.record_payment(
            session,
            gym_id=gym.gym_id,
            actor=billing.Actor(gym.front_desk_id, "Desk", is_owner=False),
            request=billing.PaymentRequest(
                member_id=member_id,
                amount_paise=250_000,
                method="cash",
                paid_on=clock.today_in("Asia/Kolkata"),
                idempotency_key=key,
            ),
        )


def message_rows(gym: GymWorld) -> list[dict[str, Any]]:
    with scoped_session(gym_id=gym.gym_id) as session:
        rows = session.execute(text("SELECT template, status, provider_message_id FROM messages ORDER BY created_at"))
        return [dict(r._mapping) for r in rows]


def test_a_member_due_in_7_days_gets_one_message_and_none_after_paying() -> None:
    gym = ready_gym()
    member_id, ends_on = member_ending_in(gym, 7, mobile="+919822200011")
    at(ends_on - timedelta(days=7), 10)
    sent = send(gym)
    assert len(sent) == 1
    assert sent[0]["template"] == "reminder_before" and sent[0]["to"] == "+919822200011"
    assert sent[0]["params"]["amount"] == "₹2,500"
    assert sent[0]["params"]["due_date"] == f"{ends_on.day} {ends_on:%B}"
    assert "Pay here" in str(sent[0]["text"])
    assert len(send(gym)) == 1, "running again sends nothing new"

    renew(gym, member_id, "renew-key-1")
    for days_before in (3, 0):
        at(ends_on - timedelta(days=days_before), 11)
        assert len(send(gym)) == 1, f"nothing after paying ({days_before} days before)"
    at(ends_on + timedelta(days=3), 11)
    assert len(send(gym)) == 1


def test_reminders_go_3_days_before_on_the_due_date_and_once_overdue_then_the_member_is_on_the_call_list() -> None:
    gym = ready_gym()
    member_id, ends_on = member_ending_in(gym, 3)
    expected = []
    for offset, template in ((-3, "reminder_before"), (0, "reminder_due"), (3, "reminder_overdue")):
        at(ends_on + timedelta(days=offset), 12)
        expected.append(template)
        assert [m["template"] for m in reversed(send(gym))] == expected
    at(ends_on + timedelta(days=4), 12)
    assert len(send(gym)) == 3, "one overdue message only"
    at(ends_on + timedelta(days=10), 12)
    assert len(send(gym)) == 3
    with scoped_session(gym_id=gym.gym_id) as session:
        listed = reminders.call_list(session, gym.gym_id)
    assert [row["member_id"] for row in listed] == [member_id]
    assert listed[0]["overdue_message_status"] == "delivered" and listed[0]["days_overdue"] == 10


def test_messages_go_out_between_9_am_and_8_pm_only() -> None:
    gym = ready_gym()
    _, ends_on = member_ending_in(gym, 7)
    day = ends_on - timedelta(days=7)
    for hour, minute in ((8, 59), (20, 0), (23, 30), (6, 0)):
        at(day, hour, minute)
        assert send(gym) == [], f"{hour}:{minute:02d} is outside sending hours"
    at(day, 9, 0)
    assert len(send(gym)) == 1


def test_a_reminder_missed_while_the_worker_was_down_goes_the_next_day() -> None:
    gym = ready_gym()
    _, ends_on = member_ending_in(gym, 7)
    at(ends_on - timedelta(days=6), 9, 30)
    assert [m["template"] for m in send(gym)] == ["reminder_before"]


def test_the_owner_can_change_the_reminder_days() -> None:
    gym = ready_gym()
    owner = client(gym.owner_id)
    version = owner.get("/api/v1/gym/settings").json()["version"]
    assert owner.put("/api/v1/gym/settings", json={"version": version, "reminder_days": [10]}).status_code == 200
    _, ends_on = member_ending_in(gym, 10)
    at(ends_on - timedelta(days=7), 10)
    assert send(gym) == []
    at(ends_on - timedelta(days=10), 10)
    assert len(send(gym)) == 1


def test_removed_and_frozen_members_get_no_reminders() -> None:
    gym = ready_gym()
    removed_id, ends_on = member_ending_in(gym, 7)
    frozen_id, _ = member_ending_in(gym, 7)
    assert client(gym.owner_id).post(f"/api/v1/members/{removed_id}/remove", json={}).status_code == 200
    today = date.fromisoformat(today_iso())
    response = client(gym.owner_id).post(
        f"/api/v1/members/{frozen_id}/freeze", json={"starts_on": today.isoformat(), "days": 14}
    )
    assert response.status_code == 200, response.text
    at(ends_on - timedelta(days=7), 10)
    assert send(gym) == []


def test_an_expired_member_with_no_visit_for_30_days_is_inactive_and_gets_no_more_reminders(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The overdue reminder moves past day 30, so only the Inactive status can hold it back.
    # A member who still comes is the proof that it would otherwise go.
    monkeypatch.setattr(get_settings(), "OVERDUE_REMINDER_DAYS", 35)
    gym = ready_gym()
    gone_id, ends_on = member_ending_in(gym, 7, mobile="+919822200031")
    coming_id, coming_ends_on = member_ending_in(gym, 7, mobile="+919822200032")
    assert coming_ends_on == ends_on
    at(ends_on + timedelta(days=30), 18)
    with scoped_session(gym_id=gym.gym_id) as session:
        attendance.check_in_by_staff(
            session,
            gym_id=gym.gym_id,
            member_id=coming_id,
            actor_id=gym.front_desk_id,
            actor_name="Front desk",
            client_key="still-coming",
        )
    at(ends_on + timedelta(days=35), 10)
    with scoped_session(gym_id=gym.gym_id) as session:
        statuses = {p.id: p.status for p in members.member_snapshots(session, gym.gym_id)}
    assert (statuses[gone_id], statuses[coming_id]) == ("inactive", "expired")
    sent = send(gym)
    assert [(m["template"], m["to"]) for m in sent] == [("reminder_overdue", "+919822200032")]


def test_a_member_who_stopped_promotions_still_gets_payment_reminders() -> None:
    gym = ready_gym()
    member_id, ends_on = member_ending_in(gym, 7)
    user_id = make_user()
    with scoped_session(gym_id=gym.gym_id) as session:
        members.link_account(session, gym_id=gym.gym_id, member_id=member_id, user_id=user_id)
    add_role(gym.gym_id, user_id, "member")
    response = client(user_id, gym.gym_id).put("/api/v1/me/promotions", json={"allowed": False})
    assert response.status_code == 204, response.text
    assert client(gym.front_desk_id).get(f"/api/v1/members/{member_id}").json()["promo_opt_out"] is True
    at(ends_on - timedelta(days=7), 10)
    assert len(send(gym)) == 1


def test_the_owner_sees_whether_each_message_was_sent_delivered_or_failed() -> None:
    gym = ready_gym()
    _, ends_on = member_ending_in(gym, 7, mobile="+919822200000")  # The fake refuses numbers ending 0000.
    member_ending_in(gym, 7, mobile="+919822200022")
    listed = client(gym.owner_id).get("/api/v1/messages").json()["items"]
    assert {(m["template"], m["status"]) for m in listed} == {("receipt", "failed"), ("receipt", "delivered")}
    assert all(m["member_name"] == "Rahul Patil" for m in listed)
    assert client(gym.front_desk_id).get("/api/v1/messages").status_code == 403
    at(ends_on - timedelta(days=7), 10)
    reminders.send_due_reminders(gym.gym_id)
    statuses = sorted((r["template"], r["status"]) for r in message_rows(gym))
    assert ("reminder_before", "failed") in statuses and ("reminder_before", "delivered") in statuses


def test_a_failed_reminder_is_tried_at_most_three_times() -> None:
    gym = ready_gym()
    _, ends_on = member_ending_in(gym, 7, mobile="+919822200000")
    at(ends_on - timedelta(days=7), 10)
    for _ in range(5):
        reminders.send_due_reminders(gym.gym_id)
    with scoped_session(gym_id=gym.gym_id) as session:
        attempts = session.execute(text("SELECT attempts FROM messages WHERE template = 'reminder_before'")).scalar()
    assert attempts == 3


def test_a_retried_receipt_job_sends_the_receipt_once() -> None:
    gym = ready_gym()
    member = add_member(gym, starts_on=today_iso())
    payment = pay(gym, member["id"])
    deliver_messages()
    with scoped_session(gym_id=gym.gym_id) as session:
        invoice_id = session.execute(
            text("SELECT id FROM invoices WHERE payment_id = :p"), {"p": payment["id"]}
        ).scalar_one()
    billing.send_receipt_job(gym.gym_id, {"invoice_id": str(invoice_id)})
    assert len([m for m in deliver_messages() if m["template"] == "receipt"]) == 1


def sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def report(provider_id: str, status: str, stamp: int = 1_800_000_000) -> bytes:
    statuses = [{"id": provider_id, "status": status, "timestamp": str(stamp)}]
    return json.dumps({"entry": [{"changes": [{"value": {"statuses": statuses}}]}]}).encode()


def test_delivery_reports_move_a_message_forward_and_never_back(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "WHATSAPP_WEBHOOK_SECRET", "test-webhook-secret")
    gym = ready_gym()
    member_ending_in(gym, 30)
    provider_id = message_rows(gym)[0]["provider_message_id"]
    anonymous = client()
    for status, expected in (("read", "read"), ("sent", "read"), ("failed", "read")):
        body = report(provider_id, status)
        response = anonymous.post(
            "/api/v1/webhooks/whatsapp",
            content=body,
            headers={"X-Hub-Signature-256": sign(body, "test-webhook-secret")},
        )
        assert response.status_code == 204, response.text
        assert message_rows(gym)[0]["status"] == expected


def test_delivery_reports_with_a_bad_signature_change_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    gym = ready_gym()
    member_ending_in(gym, 30)
    provider_id = message_rows(gym)[0]["provider_message_id"]
    body = report(provider_id, "read")
    assert client().post("/api/v1/webhooks/whatsapp", content=body).status_code == 403, "no secret, no webhook"
    monkeypatch.setattr(get_settings(), "WHATSAPP_WEBHOOK_SECRET", "test-webhook-secret")
    response = client().post(
        "/api/v1/webhooks/whatsapp", content=body, headers={"X-Hub-Signature-256": sign(body, "x")}
    )
    assert response.status_code == 403
    assert message_rows(gym)[0]["status"] == "delivered"


def test_webhook_verification_returns_the_challenge_only_for_the_right_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "WHATSAPP_WEBHOOK_SECRET", "test-webhook-secret")
    params = {"hub.mode": "subscribe", "hub.verify_token": "test-webhook-secret", "hub.challenge": "1234"}
    response = client().get("/api/v1/webhooks/whatsapp", params=params)
    assert response.status_code == 200 and response.text == "1234"
    params["hub.verify_token"] = "wrong"
    assert client().get("/api/v1/webhooks/whatsapp", params=params).status_code == 403


def test_staff_note_a_call_and_the_call_list_shows_it() -> None:
    gym = ready_gym()
    member_id, _ = member_ending_in(gym, -5)
    desk = client(gym.front_desk_id)
    listed = desk.get("/api/v1/call-list").json()["items"]
    assert [row["member_id"] for row in listed] == [str(member_id)]
    assert listed[0]["last_call"] is None
    response = desk.post(f"/api/v1/members/{member_id}/calls", json={"outcome": "will_pay", "note": "Comes Monday"})
    assert response.status_code == 204, response.text
    last = desk.get("/api/v1/call-list").json()["items"][0]["last_call"]
    assert last["outcome"] == "will_pay" and last["note"] == "Comes Monday"
    assert desk.post(f"/api/v1/members/{member_id}/calls", json={"outcome": "maybe"}).status_code == 422


def test_a_member_who_paid_leaves_the_call_list() -> None:
    gym = ready_gym()
    member_id, _ = member_ending_in(gym, -5)
    pay(gym, member_id, key="renewal-after-expiry")
    assert client(gym.front_desk_id).get("/api/v1/call-list").json()["items"] == []


def test_another_gym_sees_none_of_these_messages_or_calls() -> None:
    gym = ready_gym()
    member_ending_in(gym, -5)
    other = make_gym("strong-gym", "Strong Gym")
    assert client(other.owner_id).get("/api/v1/messages").json()["items"] == []
    assert client(other.owner_id).get("/api/v1/call-list").json()["items"] == []
