from uuid import UUID

from fastapi import APIRouter

from app.core.context import AnyGymRole, OwnerOnly
from app.modules.plans import rules, schemas
from app.modules.plans import service as plans

router = APIRouter(tags=["plans"])


def _out(view: plans.PlanView) -> schemas.PlanOut:
    return schemas.PlanOut(
        **{k: getattr(view, k) for k in schemas.PlanOut.model_fields if k not in ("can_be_chosen", "sentence")},
        can_be_chosen=view.can_be_chosen,
        sentence=rules.fee_sentence(view.length_months, view.price_paise),
    )


@router.get("/plans", response_model=list[schemas.PlanOut])
def list_plans(ctx: AnyGymRole) -> list[schemas.PlanOut]:
    """Owners see every plan; everyone else only plans with a fee that are offered."""
    views = plans.list_plans(ctx.session, ctx.gym_id, include_unpriced=ctx.has("owner"))
    return [_out(v) for v in views]


@router.post("/plans", response_model=schemas.PlanOut, status_code=201)
def create_plan(body: schemas.PlanIn, ctx: OwnerOnly) -> schemas.PlanOut:
    return _out(
        plans.create_plan(
            ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, actor_name=ctx.name, **body.model_dump()
        )
    )


@router.put("/plans/{plan_id}", response_model=schemas.PlanOut)
def change_plan(plan_id: UUID, body: schemas.PlanIn, ctx: OwnerOnly) -> schemas.PlanOut:
    return _out(
        plans.change_plan(
            ctx.session,
            gym_id=ctx.gym_id,
            actor_id=ctx.user_id,
            actor_name=ctx.name,
            plan_id=plan_id,
            **body.model_dump(),
        )
    )


@router.post("/plans/{plan_id}/offer", response_model=schemas.PlanOut)
def set_offered(plan_id: UUID, body: schemas.OfferIn, ctx: OwnerOnly) -> schemas.PlanOut:
    return _out(
        plans.set_offered(
            ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, plan_id=plan_id, is_offered=body.is_offered
        )
    )


@router.get("/plans/{plan_id}/history", response_model=list[schemas.PlanChange])
def plan_history(plan_id: UUID, ctx: OwnerOnly) -> list[schemas.PlanChange]:
    return [schemas.PlanChange.model_validate(c) for c in plans.history(ctx.session, ctx.gym_id, plan_id)]
