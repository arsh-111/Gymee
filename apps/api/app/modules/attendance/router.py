from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query

from app.core.clock import clock
from app.core.context import MemberOnly, OwnerOnly, Staff
from app.modules.attendance import schemas
from app.modules.attendance import service as attendance

router = APIRouter(tags=["attendance"])

# B5: any call that creates a visit carries its own unique key.
IdempotencyKey = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)]


@router.post("/visits/location", response_model=schemas.LocationResult)
def check_in_by_location(
    body: schemas.LocationIn, ctx: MemberOnly, idempotency_key: IdempotencyKey
) -> schemas.LocationResult:
    """ATT-15, ATT-17: the member's phone sends one reading; the server decides."""
    result, visit = attendance.check_in_by_location(
        ctx.session,
        gym_id=ctx.gym_id,
        user_id=ctx.user_id,
        latitude=body.latitude,
        longitude=body.longitude,
        accuracy_m=body.accuracy_m,
        client_key=f"location:{ctx.user_id}:{idempotency_key}",
    )
    return schemas.LocationResult(
        result=result, visit=schemas.VisitOut(**attendance.describe_visit(visit)) if visit else None
    )


@router.post("/visits/manual", response_model=schemas.ManualResult)
def check_in_by_staff(body: schemas.ManualIn, ctx: Staff, idempotency_key: IdempotencyKey) -> schemas.ManualResult:
    """ATT-4: check a member in by name. The visit records who did it."""
    outcome = attendance.check_in_by_staff(
        ctx.session,
        gym_id=ctx.gym_id,
        member_id=body.member_id,
        actor_id=ctx.user_id,
        actor_name=ctx.name,
        client_key=f"manual:{ctx.user_id}:{idempotency_key}",
    )
    assert outcome.visit is not None
    return schemas.ManualResult(
        is_new_visit=outcome.is_new_visit, visit=schemas.VisitOut(**attendance.describe_visit(outcome.visit))
    )


@router.post("/visits/{visit_id}/undo", response_model=schemas.VisitOut)
def undo_visit(visit_id: UUID, ctx: MemberOnly) -> schemas.VisitOut:
    """ATT-18: "Not at the gym?" on the same day."""
    visit = attendance.undo_location_visit(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, visit_id=visit_id)
    return schemas.VisitOut(**attendance.describe_visit(visit))


@router.post("/visits/{visit_id}/correct", response_model=schemas.VisitOut)
def correct_visit(visit_id: UUID, body: schemas.CorrectionIn, ctx: OwnerOnly) -> schemas.VisitOut:
    """ATT-6: remove or move a visit with a reason; the original is kept."""
    visit = attendance.correct_visit(
        ctx.session,
        gym_id=ctx.gym_id,
        actor_id=ctx.user_id,
        actor_name=ctx.name,
        visit_id=visit_id,
        action=body.action,
        reason=body.reason,
        started_at=body.started_at,
    )
    return schemas.VisitOut(**attendance.describe_visit(visit))


@router.post("/visits/{visit_id}/check-out", response_model=schemas.VisitOut)
def check_out_own(visit_id: UUID, ctx: MemberOnly) -> schemas.VisitOut:
    """Proposed ATT-22: the member says they are leaving; again moves the end to now."""
    visit = attendance.check_out_own(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, visit_id=visit_id)
    return schemas.VisitOut(**attendance.describe_visit(visit))


@router.post("/members/{member_id}/check-out", response_model=schemas.VisitOut)
def check_out_member(member_id: UUID, ctx: Staff) -> schemas.VisitOut:
    """Proposed ATT-22: the front desk checks a member out of today's open visit."""
    visit = attendance.check_out_by_staff(ctx.session, gym_id=ctx.gym_id, member_id=member_id, actor_name=ctx.name)
    return schemas.VisitOut(**attendance.describe_visit(visit))


@router.get("/members/{member_id}/visits", response_model=schemas.MemberVisits)
def member_visits(member_id: UUID, ctx: Staff) -> schemas.MemberVisits:
    return schemas.MemberVisits.model_validate(attendance.member_visits(ctx.session, ctx.gym_id, member_id))


@router.get("/me/visits", response_model=schemas.OwnVisits)
def own_visits(ctx: MemberOnly, month: Annotated[date | None, Query()] = None) -> schemas.OwnVisits:
    """APP-1: days visited in a month (any day of the month may be sent)."""
    chosen = month or clock.today_in(ctx.timezone)
    return schemas.OwnVisits.model_validate(attendance.own_visits(ctx.session, ctx.gym_id, ctx.user_id, chosen))
