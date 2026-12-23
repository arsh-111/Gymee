from uuid import UUID

from fastapi import APIRouter

from app.core.context import CurrentUser, OwnerOnly
from app.modules.members import schemas
from app.modules.members import service as members

router = APIRouter(tags=["joining"])


@router.post("/join-requests", response_model=schemas.JoinResult)
def join_with_code(body: schemas.JoinIn, user: CurrentUser) -> schemas.JoinResult:
    """USR-3: ask to join with the gym's code; joins at once if staff already added you."""
    outcome = members.join_with_code(
        user.session,
        user_id=user.user_id,
        raw_code=body.code,
        route=body.route,
        share_date_of_birth=body.share_date_of_birth,
    )
    return schemas.JoinResult(
        status="joined" if outcome.status == "joined" else "open",
        gym_name=outcome.gym.name,
        gym_city=outcome.gym.city,
        request_id=outcome.request_id,
    )


@router.post("/join-requests/{request_id}/approve", response_model=schemas.Approved)
def approve_join_request(request_id: UUID, body: schemas.ApproveIn, ctx: OwnerOnly) -> schemas.Approved:
    """USR-4: the owner approves with a plan; the person becomes a member, Pending payment."""
    member_id = members.approve_join_request(
        ctx.session,
        gym_id=ctx.gym_id,
        actor_id=ctx.user_id,
        request_id=request_id,
        plan_id=body.plan_id,
        starts_on=body.starts_on,
    )
    return schemas.Approved(member_id=member_id)


@router.post("/me/gyms/{gym_id}/leave", status_code=204)
def leave_gym(gym_id: UUID, user: CurrentUser) -> None:
    """USR-8: leave a gym. The gym is checked against the person's own roles."""
    members.leave_gym(user.session, user_id=user.user_id, gym_id=gym_id)
