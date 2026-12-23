"""Home screen numbers (DSH-1, DSH-2, DSH-3, DSH-5). Reads through other modules' services
and owns no tables (B3).

Money is shown to the owner only; the front desk sees today's collection alone
("Roles and permissions": revenue and reports).
"""

from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.settings import get_settings
from app.modules.attendance import service as attendance
from app.modules.billing import service as billing
from app.modules.members import service as members
from app.modules.plans import service as plans

CURRENT = ("active", "due_soon")
NOT_VISITED_SHOWN = 20


def _amount_owed(session: Session, gym_id: UUID, member_id: UUID) -> int:
    """What the member owes next: a balance, or the renewal at today's fee. 0 when the
    plan no longer has a fee to renew on."""
    try:
        return int(billing.payment_quote(session, gym_id, member_id, None)["amount_paise"])
    except AppError:
        return 0


def dashboard(session: Session, gym_id: UUID, *, is_owner: bool, plan_months: int | None) -> dict[str, Any]:
    """DSH-1, DSH-2 and DSH-5 in one read.

    Due in 7 days: a current period ending within the gym's due-soon days (7 by
    default), or a part-payment balance falling due in that time. Overdue: expired
    members (not yet inactive) at today's renewal fee, plus balances past their date.
    """
    facts = members.gym_facts(session, gym_id)
    today, horizon = facts.today, facts.today + timedelta(days=facts.due_soon_days)
    snapshots = members.member_snapshots(session, gym_id)
    due = [
        s
        for s in snapshots
        if s.status in CURRENT
        and (
            (s.ends_on is not None and s.ends_on <= horizon)
            or (s.balance_paise > 0 and s.balance_due_on is not None and today <= s.balance_due_on <= horizon)
        )
    ]
    overdue = [
        s
        for s in snapshots
        if s.status == "expired"
        or (s.status in CURRENT and s.balance_paise > 0 and s.balance_due_on is not None and s.balance_due_on < today)
    ]
    cutoff = today - timedelta(days=get_settings().NOT_VISITED_DAYS)
    not_visited = sorted(
        (s for s in snapshots if s.status in CURRENT and (s.last_visit_on is None or s.last_visit_on < cutoff)),
        key=lambda s: (s.last_visit_on is not None, s.last_visit_on, s.name.lower()),
    )
    month = billing.list_payments(session, gym_id, from_on=today.replace(day=1), to_on=today)
    collected_today = sum(
        p["amount_paise"] - p["refunded_paise"]
        for p in month["items"]
        if p["paid_on"] == today and p["status"] != "voided"
    )
    result: dict[str, Any] = {
        "today": today,
        "active_members": sum(1 for s in snapshots if s.status in CURRENT),
        "due_soon_days": facts.due_soon_days,
        "due_members": len(due),
        "overdue_members": len(overdue),
        "visits_today": attendance.visits_on(session, gym_id, today),
        "collected_today_paise": collected_today,
        "not_visited_days": get_settings().NOT_VISITED_DAYS,
        "not_visited_count": len(not_visited),
        "not_visited": [
            {"id": s.id, "name": s.name, "mobile": s.mobile, "last_visit_on": s.last_visit_on, "status": s.status}
            for s in not_visited[:NOT_VISITED_SHOWN]
        ],
        "collected_this_month_paise": None,
        "due_amount_paise": None,
        "overdue_paise": None,
        "productivity": None,
        "plan_lengths": [],
    }
    if not is_owner:
        return result
    plan_list = plans.list_plans(session, gym_id, include_unpriced=True)
    plan_ids = {p.id for p in plan_list if p.length_months == plan_months} if plan_months else None
    result |= {
        "collected_this_month_paise": month["collected_paise"],
        "due_amount_paise": sum(_amount_owed(session, gym_id, s.id) for s in due),
        "overdue_paise": sum(_amount_owed(session, gym_id, s.id) for s in overdue),
        "productivity": attendance.productivity_summary(session, gym_id, snapshots, plan_ids),
        "plan_lengths": sorted({p.length_months for p in plan_list}),
    }
    return result
