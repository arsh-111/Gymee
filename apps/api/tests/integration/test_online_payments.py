"""Automatic collection (phase 12): payment links (PAY-6), UPI AutoPay (PAY-7), gateway
webhooks and the daily comparison (NFR-5, B11), against the fake gateway, whose webhooks
take the same way in as Razorpay's."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.clock import clock
from app.core.db import scoped_session
from app.core.settings import get_settings
from app.integrations.payments import get_fake_gateway
from app.integrations.payments.fake import FakeGateway
from app.modules.billing import jobs as billing_jobs
from app.modules.billing import online
from app.modules.billing import service as billing
from app.modules.billing.models import MandateDebit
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
    next_mobile,
    pay,
    plan_id_for,
    today_iso,
)

FEE = 250_000
IST = ZoneInfo("Asia/Kolkata")


@pytest.fixture(autouse=True)
def switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "FEATURE_ONLINE_PAYMENTS", True)
    monkeypatch.setattr(settings, "FEATURE_AUTOPAY", True)
    # The member helper can land the end date a few days past the target.
    monkeypatch.setattr(settings, "AUTOPAY_DEBIT_DAYS_BEFORE", 7)


def ready_gym(code: str = "ironhouse-pune", name: str = "Iron House Gym") -> GymWorld:
    gym = make_gym(code, name)
    finish_setup(gym)
    return gym


def member_ending_in(gym: GymWorld, days: int, mobile: str | None = None) -> tuple[UUID, date]:
    """A paid 3-month member whose period ends `days` from today, or a day or two later
    where month lengths skip it. Returns the real end date."""
    target = date.fromisoformat(today_iso()) + timedelta(days=days)
    start = target - timedelta(days=100)
    while members.period_end(start, 3) < target:
        start += timedelta(days=1)
    member = add_member(gym, mobile=mobile, starts_on=start.isoformat())
    pay(gym, member["id"])
    deliver_messages()
    return UUID(str(member["id"])), members.period_end(start, 3)


def signed_in_member(gym: GymWorld, member_id: UUID) -> TestClient:
    user_id = make_user()
    with scoped_session(gym_id=gym.gym_id) as session:
        members.link_account(session, gym_id=gym.gym_id, member_id=member_id, user_id=user_id)
    add_role(gym.gym_id, user_id, "member")
    return client(user_id, gym.gym_id)


def fake_gateway() -> FakeGateway:
    fake = get_fake_gateway()
    assert fake is not None
    return fake


def gateway_id(url: str) -> str:
    return url.rsplit("/", 1)[1]


def act_at_gateway(record_id: str, outcome: str) -> None:
    """What the member or their bank does on the fake checkout page. The worker then
    processes the gateway's webhooks."""
    response = client().post(f"/api/v1/dev/gateway/{record_id}/complete", json={"outcome": outcome})
    assert response.status_code == 200, response.text
    deliver_messages()


def fees(me: TestClient) -> dict[str, Any]:
    response = me.get("/api/v1/me/fees")
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def online_payments(gym: GymWorld, member_id: UUID) -> list[dict[str, Any]]:
    rows = client(gym.owner_id).get(f"/api/v1/members/{member_id}/payments").json()
    return [p for p in rows if p["method"] == "online"]


def autopay_on(gym: GymWorld, member_id: UUID) -> tuple[TestClient, dict[str, Any]]:
    me = signed_in_member(gym, member_id)
    mandate: dict[str, Any] = me.post("/api/v1/mandates").json()
    act_at_gateway(gateway_id(mandate["approval_url"]), "approve")
    return me, mandate


def debits(gym: GymWorld) -> list[MandateDebit]:
    with scoped_session(gym_id=gym.gym_id) as session:
        rows = list(session.scalars(select(MandateDebit).where(MandateDebit.gym_id == gym.gym_id)))
        session.expunge_all()
    return rows


def at_ten_today() -> None:
    """Inside sending hours (MSG-4). Before any sign-in, so tokens share the frozen time."""
    today = date.fromisoformat(today_iso())
    clock.freeze(datetime(today.year, today.month, today.day, 10, tzinfo=IST).astimezone(UTC))


def remind_on(gym: GymWorld, ends_on: date) -> None:
    """Reminder days that make one reminder due today for a period ending on ends_on."""
    owner = client(gym.owner_id)
    version = owner.get("/api/v1/gym/settings").json()["version"]
    days = (ends_on - date.fromisoformat(today_iso())).days
    assert owner.put("/api/v1/gym/settings", json={"version": version, "reminder_days": [days]}).status_code == 200


def reminded(gym: GymWorld) -> list[str]:
    reminders.send_due_reminders(gym.gym_id)
    return [str(m["to"]) for m in deliver_messages() if str(m["template"]).startswith("reminder_")]


# --- Payment links (PAY-6) ----------------------------------------------------------


def test_a_member_pays_online_by_link_and_is_renewed_without_staff_action() -> None:
    gym = ready_gym()
    mobile = next_mobile()
    member_id, _ = member_ending_in(gym, 2, mobile=mobile)
    me = signed_in_member(gym, member_id)
    before = fees(me)
    assert before["can_pay_online"] and before["next_payment"]["amount_paise"] == FEE
    created = me.post("/api/v1/payment-links")
    assert created.status_code == 201, created.text
    link = created.json()
    assert link["amount_paise"] == FEE and link["status"] == "created"
    # Asking again gives the same open link (rule 4).
    assert me.post("/api/v1/payment-links").json()["id"] == link["id"]
    # Nothing counts until the gateway confirms, never from the member's screen (Part A).
    assert online_payments(gym, member_id) == []
    act_at_gateway(gateway_id(link["url"]), "pay")
    (paid,) = online_payments(gym, member_id)
    assert paid["amount_paise"] == FEE and paid["recorded_by_name"] == "Payment link" and not paid["is_flagged"]
    assert fees(me)["next_payment"] is None  # renewed
    assert any(m["template"] == "receipt" and m["to"] == mobile for m in deliver_messages())


def test_staff_send_a_link_by_whatsapp_and_nothing_owed_means_no_link() -> None:
    gym = ready_gym()
    mobile = next_mobile()
    member_id, _ = member_ending_in(gym, 2, mobile=mobile)
    desk = client(gym.front_desk_id)
    sent = desk.post(f"/api/v1/members/{member_id}/payment-links")
    assert sent.status_code == 201, sent.text
    (message,) = [m for m in deliver_messages() if m["template"] == "payment_link"]
    assert message["to"] == mobile and message["params"]["link"] == sent.json()["url"]  # type: ignore[index]
    act_at_gateway(gateway_id(sent.json()["url"]), "pay")
    refused = desk.post(f"/api/v1/members/{member_id}/payment-links")
    assert refused.status_code == 409 and refused.json()["code"] == "nothing_owed"


def test_a_repeated_or_replayed_gateway_webhook_records_one_payment_and_unsigned_ones_are_refused() -> None:
    gym = ready_gym()
    member_id, _ = member_ending_in(gym, 2)
    url = signed_in_member(gym, member_id).post("/api/v1/payment-links").json()["url"]
    (webhook,), _ = fake_gateway().complete(gateway_id(url), "pay")
    gateway = TestClient(client().app)

    def post(body: bytes, signature: str, event_id: str) -> int:
        headers = {"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": event_id}
        return gateway.post("/api/v1/webhooks/razorpay", content=body, headers=headers).status_code

    assert post(webhook.body, webhook.signature, webhook.event_id) == 204
    assert post(webhook.body, webhook.signature, webhook.event_id) == 204  # delivered again
    assert post(webhook.body, webhook.signature, "evt_dashboard_retry") == 204  # a retry gets a new id
    assert post(webhook.body.replace(b'"amount": 250000', b'"amount": 1000'), webhook.signature, "evt_forged") == 403
    assert post(webhook.body, "", "evt_unsigned") == 403
    deliver_messages()
    assert len(online_payments(gym, member_id)) == 1


def test_the_daily_comparison_records_a_payment_whose_webhook_was_lost_and_alerts_on_unknown_ones(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alerts: list[str] = []
    monkeypatch.setattr(online, "alert", lambda key, message: alerts.append(key) or True)
    gym = ready_gym()
    member_id, _ = member_ending_in(gym, 2)
    url = signed_in_member(gym, member_id).post("/api/v1/payment-links").json()["url"]
    fake_gateway().complete(gateway_id(url), "pay")  # paid, but the webhook never arrives
    deliver_messages()
    assert online_payments(gym, member_id) == []
    assert online.compare_with_gateway(gym.gym_id) == {"captured": 1, "unknown": 0}
    assert online.compare_with_gateway(gym.gym_id) == {"captured": 1, "unknown": 0}  # safe to repeat
    assert len(online_payments(gym, member_id)) == 1
    # Money taken at the gateway outside this system: the team hears of it.
    fake_gateway()._payment(amount=50_000, status="captured", notes={"gym_id": str(gym.gym_id)})
    assert online.compare_with_gateway(gym.gym_id)["unknown"] == 1
    assert alerts == [f"gateway-unknown:{gym.gym_id}"]


def test_the_daily_comparison_turns_on_autopay_whose_approval_webhooks_were_lost() -> None:
    gym = ready_gym()
    member_id, _ = member_ending_in(gym, 30)
    me = signed_in_member(gym, member_id)
    mandate = me.post("/api/v1/mandates").json()
    fake_gateway().complete(gateway_id(mandate["approval_url"]), "approve")  # no webhook arrives
    assert fees(me)["autopay"]["status"] == "pending"
    online.compare_with_gateway(gym.gym_id)
    assert fees(me)["autopay"]["status"] == "active"
    online.compare_with_gateway(gym.gym_id)  # safe to repeat
    assert fees(me)["autopay"]["status"] == "active"


def test_a_confirmation_that_arrives_days_late_renews_from_the_day_the_member_paid() -> None:
    gym = ready_gym()
    paid_on = date.fromisoformat(today_iso())
    member_id, _ = member_ending_in(gym, -10)  # expired ten days ago, no visits since
    url = signed_in_member(gym, member_id).post("/api/v1/payment-links").json()["url"]
    (webhook,), _ = fake_gateway().complete(gateway_id(url), "pay")
    clock.freeze(clock.now() + timedelta(days=3))  # the confirmation reaches us three days later
    billing.receive_webhook(webhook.body, webhook.signature, webhook.event_id)
    deliver_messages()
    with scoped_session(gym_id=gym.gym_id) as session:
        period = members.current_period_view(session, member_id)
    assert period is not None and period.starts_on == paid_on


# --- UPI AutoPay (PAY-7) ------------------------------------------------------------


def test_a_member_turns_autopay_on_and_off_themselves() -> None:
    gym = ready_gym()
    member_id, _ = member_ending_in(gym, 20)
    me = signed_in_member(gym, member_id)
    started = me.post("/api/v1/mandates")
    assert started.status_code == 201, started.text
    mandate = started.json()
    assert mandate["status"] == "pending" and mandate["amount_paise"] == FEE and mandate["approval_url"]
    assert me.post("/api/v1/mandates").json()["id"] == mandate["id"]  # rule 4
    approval_id = gateway_id(mandate["approval_url"])
    act_at_gateway(approval_id, "approve")
    assert fees(me)["autopay"]["status"] == "active"
    assert client(gym.front_desk_id).get(f"/api/v1/members/{member_id}/autopay").json()["status"] == "active"
    stopped = me.post(f"/api/v1/mandates/{mandate['id']}/cancel")
    assert stopped.status_code == 200 and stopped.json()["status"] == "cancelled"
    deliver_messages()  # the gateway is told by a job
    assert fake_gateway().find(approval_id)["status"] == "cancelled"
    assert me.post(f"/api/v1/mandates/{mandate['id']}/cancel").json()["status"] == "cancelled"
    other_id, _ = member_ending_in(gym, 20)
    theirs = signed_in_member(gym, other_id).post("/api/v1/mandates").json()
    assert me.post(f"/api/v1/mandates/{theirs['id']}/cancel").status_code == 404


def test_autopay_pays_the_renewal_once_and_the_member_gets_no_reminder_meanwhile() -> None:
    at_ten_today()
    gym = ready_gym()
    mobile, control = next_mobile(), next_mobile()
    member_id, ends_on = member_ending_in(gym, 2, mobile=mobile)
    member_ending_in(gym, 2, mobile=control)
    autopay_on(gym, member_id)
    remind_on(gym, ends_on)
    sent = reminded(gym)
    assert mobile not in sent
    billing_jobs.request_autopay_debits()
    billing_jobs.request_autopay_debits()  # asking again asks nothing more (rule 4)
    (debit,) = debits(gym)
    assert debit.status == "requested" and debit.due_on == ends_on and debit.amount_paise == FEE
    assert debit.provider_order_id is not None
    act_at_gateway(debit.provider_order_id, "pay")
    (debit,) = debits(gym)
    assert debit.status == "paid"
    (paid,) = online_payments(gym, member_id)
    assert paid["recorded_by_name"] == "UPI AutoPay" and not paid["is_flagged"]
    billing_jobs.request_autopay_debits()
    assert len(debits(gym)) == 1  # renewed: nothing more to take


def test_a_failed_debit_sends_a_payment_link_and_brings_back_the_reminders() -> None:
    at_ten_today()
    gym = ready_gym()
    mobile = next_mobile()
    member_id, ends_on = member_ending_in(gym, 2, mobile=mobile)
    autopay_on(gym, member_id)
    remind_on(gym, ends_on)
    billing_jobs.request_autopay_debits()
    (debit,) = debits(gym)
    assert debit.provider_order_id is not None
    act_at_gateway(debit.provider_order_id, "fail")
    (debit,) = debits(gym)
    assert debit.status == "failed" and debit.failure_reason
    (notice,) = [m for m in deliver_messages() if m["template"] == "autopay_failed"]
    assert notice["to"] == mobile and "/dev/pay/" in str(notice["params"]["link"])  # type: ignore[index]
    assert mobile in reminded(gym)


def test_cash_paid_before_the_debit_skips_it_and_cash_paid_after_it_flags_the_debit() -> None:
    gym = ready_gym()
    early_id, _ = member_ending_in(gym, 2)
    late_id, _ = member_ending_in(gym, 2)
    autopay_on(gym, early_id)
    autopay_on(gym, late_id)
    pay(gym, early_id)  # renewed in cash before any debit was asked for
    billing_jobs.request_autopay_debits()
    (debit,) = debits(gym)
    assert debit.member_id == late_id and debit.provider_order_id is not None
    pay(gym, late_id)  # too late: the bank already has the debit
    act_at_gateway(debit.provider_order_id, "pay")
    (paid,) = online_payments(gym, late_id)
    assert paid["is_flagged"] and paid["flag_reason"] == "already_renewed"


def test_a_new_fee_is_not_debited_until_the_member_approves_it() -> None:
    gym = ready_gym()
    member_id, _ = member_ending_in(gym, 2)
    me, _ = autopay_on(gym, member_id)
    plan_id = plan_id_for(gym, 3)
    changed = client(gym.owner_id).put(f"/api/v1/plans/{plan_id}", json={"length_months": 3, "price_paise": 280_000})
    assert changed.status_code == 200, changed.text
    billing_jobs.request_autopay_debits()
    assert debits(gym) == []
    view = fees(me)["autopay"]
    assert view["needs_new_approval"] and view["fee_paise"] == 280_000
    again = me.post("/api/v1/mandates").json()
    assert again["status"] == "pending" and again["amount_paise"] == 280_000


def test_leaving_the_gym_cancels_autopay() -> None:
    gym = ready_gym()
    member_id, _ = member_ending_in(gym, 20)
    me, mandate = autopay_on(gym, member_id)
    assert me.post(f"/api/v1/me/gyms/{gym.gym_id}/leave").status_code == 204
    with scoped_session(gym_id=gym.gym_id) as session:
        view = online.autopay_view(session, gym.gym_id, member_id)
    assert view is not None and view["status"] == "cancelled"
    deliver_messages()
    assert fake_gateway().find(gateway_id(mandate["approval_url"]))["status"] == "cancelled"


# --- Which gyms (B12) ----------------------------------------------------------------


def test_online_payments_are_offered_only_where_the_gateway_account_belongs(monkeypatch: pytest.MonkeyPatch) -> None:
    gym_a, gym_b = ready_gym(), ready_gym("gym-b", "Gym B")
    member_b, _ = member_ending_in(gym_b, 2)
    me_b = signed_in_member(gym_b, member_b)
    settings = get_settings()
    monkeypatch.setattr(settings, "PAYMENTS_PROVIDER", "razorpay")
    monkeypatch.setattr(settings, "PAYMENTS_GYM_ID", str(gym_a.gym_id))
    (gym_of_a,) = client(gym_a.owner_id).get("/api/v1/me").json()["gyms"]
    assert gym_of_a["features"]["online_payments"] and gym_of_a["features"]["autopay"]
    (gym_of_b,) = me_b.get("/api/v1/me").json()["gyms"]
    assert not gym_of_b["features"]["online_payments"] and not gym_of_b["features"]["autopay"]
    assert fees(me_b)["can_pay_online"] is False
    for path in ("/api/v1/payment-links", "/api/v1/mandates"):
        refused = me_b.post(path)
        assert refused.status_code == 409 and refused.json()["code"] == "feature_off"
    monkeypatch.setattr(settings, "FEATURE_ONLINE_PAYMENTS", False)
    (gym_of_a,) = client(gym_a.owner_id).get("/api/v1/me").json()["gyms"]
    assert not gym_of_a["features"]["online_payments"]


def test_a_link_asks_only_for_what_is_due_now_never_a_renewal_months_ahead() -> None:
    gym = ready_gym()
    member_id, _ = member_ending_in(gym, 60)
    refused = client(gym.front_desk_id).post(f"/api/v1/members/{member_id}/payment-links")
    assert refused.status_code == 409 and refused.json()["code"] == "nothing_owed"
    unpaid = add_member(gym, starts_on=today_iso())  # owes the first payment
    sent = client(gym.front_desk_id).post(f"/api/v1/members/{unpaid['id']}/payment-links")
    assert sent.status_code == 201 and sent.json()["amount_paise"] == FEE


def test_the_test_gateway_page_does_not_exist_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "APP_ENV", "production")
    assert client().get("/api/v1/dev/gateway/plink_x").status_code == 404
    assert client().post("/api/v1/dev/gateway/plink_x/complete", json={"outcome": "pay"}).status_code == 404
