from uuid import UUID

from fastapi import APIRouter

from app.core.context import MemberOnly, Staff
from app.modules.members import service as members
from app.modules.reminders import schemas
from app.modules.reminders import service as reminders

router = APIRouter(tags=["reminders"])


@router.get("/call-list", response_model=schemas.CallList)
def call_list(ctx: Staff) -> schemas.CallList:
    """MSG-2: members to phone after the overdue message."""
    return schemas.CallList(items=[schemas.CallListItem(**row) for row in reminders.call_list(ctx.session, ctx.gym_id)])


@router.post("/members/{member_id}/calls", status_code=204)
def record_call(member_id: UUID, body: schemas.CallNoteIn, ctx: Staff) -> None:
    reminders.record_call(
        ctx.session,
        gym_id=ctx.gym_id,
        member_id=member_id,
        actor_id=ctx.user_id,
        actor_name=ctx.name,
        outcome=body.outcome,
        note=body.note,
    )


@router.put("/me/promotions", status_code=204)
def set_promotions(body: schemas.PromotionsIn, ctx: MemberOnly) -> None:
    """MSG-7: stop or allow promotional messages. Payment notices still go out."""
    members.set_promo_opt_out(ctx.session, ctx.gym_id, ctx.user_id, not body.allowed)
