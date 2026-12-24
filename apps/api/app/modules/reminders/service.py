"""Payment reminders and the call list (MSG-1 to MSG-4)."""

from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.db import scoped_session
from app.core.errors import AppError
from app.core.ids import new_id
from app.core.logging import get_logger
from app.core.money import format_rupees
from app.core.settings import get_settings
from app.integrations.messaging import OutgoingMessage
from app.modules.billing import service as billing
from app.modules.gyms import service as gyms
from app.modules.members import service as members
from app.modules.messages import service as messages
from app.modules.reminders import rules
from app.modules.reminders.models import CallNote

log = get_logger(__name__)
TEMPLATES = {"before": "reminder_before", "due": "reminder_due", "overdue": "reminder_overdue"}
# Statuses that get no reminder: frozen members are not due, inactive and removed have gone.
SKIPPED_STATUSES = ("frozen", "inactive", "removed", "pending_payment")
CALL_OUTCOMES = ("will_pay", "no_answer", "not_coming_back", "other")


def _due_date_text(day: date) -> str:
    return f"{day.day} {day:%B}"


def plan_reminders(session: Session, gym_id: UUID) -> list[messages.Delivery]:
    """Today's reminders for one gym, worked out from the current dates and payments,
    so a member who has paid gets none (MSG-3). Sends nothing."""
    gym = gyms.get_gym(session, gym_id)
    if gym.suspended_at is not None:
        return []
    overdue_after = get_settings().OVERDUE_REMINDER_DAYS
    days = list(gym.reminder_days or [])
    today = clock.today_in(gym.timezone)
    window_end = today + timedelta(days=max(days, default=0))
    window_start = today - timedelta(days=overdue_after + rules.CATCH_UP_DAYS)
    link = get_settings().APP_BASE_URL.rstrip("/") + "/fees"
    # Part A: AutoPay members get reminders only once a debit fails (or the fee changes).
    on_autopay = billing.covered_by_autopay(session, gym_id)
    planned = []
    for due in members.renewals_ending_between(session, gym_id, window_start, window_end):
        if due.status in SKIPPED_STATUSES or due.member_id in on_autopay:
            continue
        found = rules.reminders_due(today, due.ends_on, days, overdue_after=overdue_after)
        if not found:
            continue
        amount = _renewal_amount(session, gym_id, due.member_id)
        if amount is None:
            continue
        reminder = found[0]
        template = TEMPLATES[reminder.kind]
        planned.append(
            messages.Delivery(
                member_id=due.member_id,
                message=OutgoingMessage(
                    due.mobile,
                    template,
                    {
                        "name": due.name,
                        "gym_name": gym.name,
                        "due_date": _due_date_text(due.ends_on),
                        "amount": format_rupees(amount),
                        "link": link,
                    },
                ),
                purpose="payment",
                # Data model: one message per reminder per due date.
                dedupe_key=f"reminder:{due.member_id}:{due.ends_on.isoformat()}:{reminder.offset_days}",
            )
        )
    return planned


def _renewal_amount(session: Session, gym_id: UUID, member_id: UUID) -> int | None:
    """The renewal price, or None when the member owes something else or the plan can no
    longer be chosen: a reminder with the wrong amount is worse than none."""
    try:
        quote = billing.payment_quote(session, gym_id, member_id, None)
    except AppError as error:
        log.info("no reminder for member %s: %s", member_id, error.code)
        return None
    if quote["kind"] != "renewal" or not quote["amount_paise"]:
        return None
    return int(quote["amount_paise"])


def send_due_reminders(gym_id: UUID) -> int:
    """Hourly job for one gym: send today's reminders inside sending hours (MSG-4).
    Safe to repeat: each reminder is sent at most once. Returns the number sent."""
    with scoped_session(gym_id=gym_id) as session:
        timezone = gyms.get_gym(session, gym_id).timezone
        if not messages.sending_hours_open(timezone):
            return 0
        planned = plan_reminders(session, gym_id)
    sent = 0
    for delivery in planned:
        if messages.deliver(gym_id, delivery) != "duplicate":
            sent += 1
    return sent


def call_list(session: Session, gym_id: UUID) -> list[dict[str, Any]]:
    """MSG-2: expired members whose overdue message day has passed, oldest first, with
    the overdue message status and the last call note."""
    gym = gyms.get_gym(session, gym_id)
    today = clock.today_in(gym.timezone)
    last_end = today - timedelta(days=get_settings().OVERDUE_REMINDER_DAYS)
    first_end = today - timedelta(days=gym.inactive_after_days + 366)
    due = [d for d in members.renewals_ending_between(session, gym_id, first_end, last_end) if d.status == "expired"]
    ids = [d.member_id for d in due]
    overdue = messages.last_message_for(session, gym_id, ids, TEMPLATES["overdue"])
    notes = _last_notes(session, gym_id, ids)
    return [
        {
            "member_id": d.member_id,
            "name": d.name,
            "mobile": d.mobile,
            "ended_on": d.ends_on,
            "days_overdue": (today - d.ends_on).days,
            "overdue_message_status": overdue[d.member_id].status if d.member_id in overdue else None,
            "last_call": notes.get(d.member_id),
        }
        for d in due
    ]


def _last_notes(session: Session, gym_id: UUID, member_ids: list[UUID]) -> dict[UUID, dict[str, Any]]:
    if not member_ids:
        return {}
    rows = session.scalars(
        select(CallNote)
        .where(CallNote.gym_id == gym_id, CallNote.member_id.in_(member_ids))
        .order_by(CallNote.created_at)
    )
    return {
        n.member_id: {
            "outcome": n.outcome,
            "note": n.note,
            "called_by_name": n.called_by_name,
            "created_at": n.created_at,
        }
        for n in rows
    }


def record_call(
    session: Session, *, gym_id: UUID, member_id: UUID, actor_id: UUID, actor_name: str, outcome: str, note: str | None
) -> None:
    """Staff note a call to a member on the call list (MSG-2). Raises not_found for a
    member of another gym and invalid_outcome for an unknown outcome."""
    members.get_member(session, gym_id, member_id)
    if outcome not in CALL_OUTCOMES:
        raise AppError("invalid_outcome", "Choose what happened on the call.", 422, "outcome")
    session.add(
        CallNote(
            id=new_id(),
            gym_id=gym_id,
            member_id=member_id,
            outcome=outcome,
            note=(note or "").strip() or None,
            called_by=actor_id,
            called_by_name=actor_name,
            created_at=clock.now(),
        )
    )
