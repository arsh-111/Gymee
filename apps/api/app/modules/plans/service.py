"""Plans and their versions (MEM-3, MEM-4, MEM-12 to MEM-14).

Only the owner changes a plan. Each change is a new version, so past payments keep the
fee they were made at. A plan without a fee cannot be chosen (MEM-13).
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError, not_found
from app.core.ids import new_id
from app.modules.audit import service as audit
from app.modules.plans import rules
from app.modules.plans.models import Plan, PlanVersion


@dataclass(frozen=True)
class PlanView:
    id: UUID
    name: str
    is_offered: bool
    version_id: UUID
    length_months: int
    price_paise: int | None
    joining_fee_paise: int
    changed_at: datetime
    changed_by_name: str

    @property
    def can_be_chosen(self) -> bool:
        return self.is_offered and self.price_paise is not None


def _validate(length_months: int, price_paise: int | None, joining_fee_paise: int) -> None:
    if not 1 <= length_months <= 36:
        raise AppError("invalid_plan_length", "A plan lasts 1 to 36 months.", 422, "length_months")
    if price_paise is not None and price_paise <= 0:
        raise AppError("invalid_amount", "Enter an amount above zero.", 422, "price_paise")
    if joining_fee_paise < 0:
        raise AppError("invalid_amount", "The joining fee cannot be negative.", 422, "joining_fee_paise")


def _latest_versions(session: Session, gym_id: UUID) -> dict[UUID, PlanVersion]:
    latest: dict[UUID, PlanVersion] = {}
    for version in session.scalars(
        select(PlanVersion).where(PlanVersion.gym_id == gym_id).order_by(PlanVersion.created_at)
    ):
        latest[version.plan_id] = version
    return latest


def list_plans(session: Session, gym_id: UUID, *, include_unpriced: bool) -> list[PlanView]:
    """Current version of each plan. Front desk and members never see a plan without a
    fee or one that is not offered (MEM-13)."""
    latest = _latest_versions(session, gym_id)
    views = []
    for plan in session.scalars(select(Plan).where(Plan.gym_id == gym_id)):
        version = latest[plan.id]
        view = PlanView(
            id=plan.id,
            name=plan.name,
            is_offered=plan.is_offered,
            version_id=version.id,
            length_months=version.length_months,
            price_paise=version.price_paise,
            joining_fee_paise=version.joining_fee_paise,
            changed_at=version.created_at,
            changed_by_name=version.created_by_name,
        )
        if include_unpriced or view.can_be_chosen:
            views.append(view)
    return sorted(views, key=lambda v: (v.length_months, v.name))


def get_plan(session: Session, gym_id: UUID, plan_id: UUID) -> PlanView:
    for view in list_plans(session, gym_id, include_unpriced=True):
        if view.id == plan_id:
            return view
    raise not_found("plan")


def choosable_plan(session: Session, gym_id: UUID, plan_id: UUID) -> PlanView:
    """The plan's current version, or an error when nobody may choose it (MEM-13)."""
    plan = get_plan(session, gym_id, plan_id)
    if plan.price_paise is None:
        raise AppError("plan_fee_missing", "Set a fee before offering this plan.", 409, "plan_id")
    if not plan.is_offered:
        raise AppError("plan_not_offered", "This plan is no longer offered.", 409, "plan_id")
    return plan


def get_version(session: Session, gym_id: UUID, version_id: UUID) -> PlanVersion:
    version = session.get(PlanVersion, version_id)
    if version is None or version.gym_id != gym_id:
        raise not_found("plan")
    return version


def _add_version(
    session: Session,
    *,
    gym_id: UUID,
    plan_id: UUID,
    length_months: int,
    price_paise: int | None,
    joining_fee_paise: int,
    actor_id: UUID | None,
    actor_name: str,
) -> PlanVersion:
    version = PlanVersion(
        id=new_id(),
        gym_id=gym_id,
        plan_id=plan_id,
        length_months=length_months,
        price_paise=price_paise,
        joining_fee_paise=joining_fee_paise,
        created_by=actor_id,
        created_by_name=actor_name,
        created_at=clock.now(),
    )
    session.add(version)
    session.flush()
    return version


def create_default_plans(session: Session, gym_id: UUID) -> None:
    """First plans for a new gym, from the defaults in Part A."""
    for length, price in rules.DEFAULT_PLANS:
        plan_id = new_id()
        session.add(Plan(id=plan_id, gym_id=gym_id, name=rules.plan_name(length), created_at=clock.now()))
        session.flush()
        _add_version(
            session,
            gym_id=gym_id,
            plan_id=plan_id,
            length_months=length,
            price_paise=price,
            joining_fee_paise=0,
            actor_id=None,
            actor_name="Defaults",
        )


def create_plan(
    session: Session,
    *,
    gym_id: UUID,
    actor_id: UUID,
    actor_name: str,
    name: str | None,
    length_months: int,
    price_paise: int | None,
    joining_fee_paise: int,
) -> PlanView:
    """MEM-3: the owner adds a plan of any length."""
    _validate(length_months, price_paise, joining_fee_paise)
    plan_id = new_id()
    session.add(
        Plan(
            id=plan_id,
            gym_id=gym_id,
            name=(name or "").strip() or rules.plan_name(length_months),
            created_at=clock.now(),
        )
    )
    session.flush()
    _add_version(
        session,
        gym_id=gym_id,
        plan_id=plan_id,
        length_months=length_months,
        price_paise=price_paise,
        joining_fee_paise=joining_fee_paise,
        actor_id=actor_id,
        actor_name=actor_name,
    )
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="plan.created",
        entity="plan",
        entity_id=plan_id,
        after={"length_months": length_months, "price_paise": price_paise},
    )
    return get_plan(session, gym_id, plan_id)


def change_plan(
    session: Session,
    *,
    gym_id: UUID,
    actor_id: UUID,
    actor_name: str,
    plan_id: UUID,
    name: str | None,
    length_months: int,
    price_paise: int | None,
    joining_fee_paise: int,
) -> PlanView:
    """MEM-3, MEM-4: a change is a new version. Current members keep their paid period;
    their next renewal uses the new fee."""
    _validate(length_months, price_paise, joining_fee_paise)
    before = get_plan(session, gym_id, plan_id)
    plan = session.get(Plan, plan_id)
    assert plan is not None
    if name and name.strip():
        plan.name = name.strip()
    unchanged = (before.length_months, before.price_paise, before.joining_fee_paise) == (
        length_months,
        price_paise,
        joining_fee_paise,
    )
    if not unchanged:
        _add_version(
            session,
            gym_id=gym_id,
            plan_id=plan_id,
            length_months=length_months,
            price_paise=price_paise,
            joining_fee_paise=joining_fee_paise,
            actor_id=actor_id,
            actor_name=actor_name,
        )
        audit.record(
            session,
            gym_id=gym_id,
            actor_user_id=actor_id,
            action="plan.changed",
            entity="plan",
            entity_id=plan_id,
            before={
                "length_months": before.length_months,
                "price_paise": before.price_paise,
                "joining_fee_paise": before.joining_fee_paise,
            },
            after={"length_months": length_months, "price_paise": price_paise, "joining_fee_paise": joining_fee_paise},
        )
    return get_plan(session, gym_id, plan_id)


def set_offered(session: Session, *, gym_id: UUID, actor_id: UUID, plan_id: UUID, is_offered: bool) -> PlanView:
    plan = session.get(Plan, plan_id)
    if plan is None or plan.gym_id != gym_id:
        raise not_found("plan")
    plan.is_offered = is_offered
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="plan.offered" if is_offered else "plan.stopped",
        entity="plan",
        entity_id=plan_id,
    )
    return get_plan(session, gym_id, plan_id)


def history(session: Session, gym_id: UUID, plan_id: UUID) -> list[dict[str, object]]:
    """MEM-14: each change with old amount, new amount, who and when. Newest first."""
    get_plan(session, gym_id, plan_id)
    versions = list(
        session.scalars(
            select(PlanVersion)
            .where(PlanVersion.gym_id == gym_id, PlanVersion.plan_id == plan_id)
            .order_by(PlanVersion.created_at, PlanVersion.id)
        )
    )
    changes: list[dict[str, object]] = []
    previous: PlanVersion | None = None
    for version in versions:
        changes.append(
            {
                "version_id": version.id,
                "old_price_paise": previous.price_paise if previous else None,
                "new_price_paise": version.price_paise,
                "old_length_months": previous.length_months if previous else None,
                "new_length_months": version.length_months,
                "joining_fee_paise": version.joining_fee_paise,
                "changed_by_name": version.created_by_name,
                "changed_at": version.created_at,
            }
        )
        previous = version
    return list(reversed(changes))
