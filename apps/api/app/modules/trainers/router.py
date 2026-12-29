from datetime import date
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, File, Query, UploadFile

from app.core.context import CurrentUser, MemberOnly, OwnerOnly, TrainerOnly, TrainerOrMember
from app.modules.trainers import schemas
from app.modules.trainers import service as trainers

router = APIRouter(tags=["trainers"])

Upload = Annotated[UploadFile, File()]


# --- The owner (TRN-1, TRN-7) ----------------------------------------------------------


@router.get("/trainers", response_model=list[schemas.TrainerOut])
def list_trainers(ctx: OwnerOnly) -> list[dict[str, Any]]:
    return trainers.list_trainers(ctx.session, ctx.gym_id)


@router.post("/trainers", response_model=schemas.TrainerAdded, status_code=201)
def add_trainer(body: schemas.TrainerIn, ctx: OwnerOnly) -> dict[str, Any]:
    """TRN-1, TRN-9: add a trainer; the invitation goes out on WhatsApp."""
    trainer, link = trainers.add_trainer(
        ctx.session,
        gym_id=ctx.gym_id,
        actor_id=ctx.user_id,
        name=body.name,
        mobile=body.mobile,
        speciality=body.speciality,
        joined_on=body.joined_on,
    )
    return {"trainer": trainers.describe_trainer(trainer), "link": link}


@router.get("/trainers/{trainer_id}", response_model=schemas.TrainerOut)
def get_trainer(trainer_id: UUID, ctx: OwnerOnly) -> dict[str, Any]:
    return trainers.describe_trainer(trainers.get_trainer(ctx.session, ctx.gym_id, trainer_id))


@router.post("/trainers/{trainer_id}/invite", response_model=schemas.TrainerInvitation)
def resend_invitation(trainer_id: UUID, ctx: OwnerOnly) -> dict[str, str]:
    link = trainers.resend_invitation(ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, trainer_id=trainer_id)
    return {"link": link}


@router.post("/trainers/{trainer_id}/leave", response_model=schemas.LeaveResult)
def trainer_left(trainer_id: UUID, body: schemas.LeaveIn, ctx: OwnerOnly) -> dict[str, int]:
    """TRN-7: the trainer leaves; trainees can be asked to move to another trainer."""
    return trainers.trainer_left(
        ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, trainer_id=trainer_id, move_to=body.move_to
    )


# --- The trainer's own profile (TRN-9) -------------------------------------------------


@router.get("/me/trainer-profile", response_model=schemas.TrainerOut)
def own_profile(ctx: TrainerOnly) -> dict[str, Any]:
    return trainers.describe_trainer(trainers.own_trainer(ctx.session, ctx.gym_id, ctx.user_id))


@router.put("/me/trainer-profile", response_model=schemas.TrainerOut)
def save_own_profile(body: schemas.ProfileIn, ctx: TrainerOnly) -> dict[str, Any]:
    changes = body.model_dump(exclude={"version"}, exclude_unset=True, mode="json")
    trainer = trainers.save_own_profile(
        ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, version=body.version, changes=changes
    )
    return trainers.describe_trainer(trainer)


@router.post("/me/trainer-profile/photo", response_model=schemas.TrainerOut)
async def upload_own_photo(photo: Upload, ctx: TrainerOnly) -> dict[str, Any]:
    trainer = trainers.set_own_photo(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, data=await photo.read())
    return trainers.describe_trainer(trainer)


# --- Engagements (TRN-3, USR-14) -------------------------------------------------------


@router.get("/trainer/members", response_model=list[schemas.PickableMember])
def pickable_members(ctx: TrainerOnly, query: Annotated[str, Query(max_length=60)] = "") -> list[dict[str, Any]]:
    """TRN-3: members a trainer can ask, by name only."""
    return trainers.pickable_members(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, query=query)


@router.get("/engagements", response_model=list[schemas.TraineeRow])
def trainer_engagements(ctx: TrainerOnly) -> list[dict[str, Any]]:
    return trainers.trainer_engagements(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id)


@router.post("/engagements", response_model=schemas.EngagementOut, status_code=201)
def propose(body: schemas.ProposeIn, ctx: TrainerOnly) -> dict[str, Any]:
    engagement = trainers.propose(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, member_id=body.member_id)
    return trainers.describe_engagement(engagement)


@router.get("/engagements/{engagement_id}", response_model=schemas.TraineeView)
def trainee_view(engagement_id: UUID, ctx: TrainerOnly) -> dict[str, Any]:
    return trainers.trainee_view(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, engagement_id=engagement_id)


@router.get("/me/engagements", response_model=list[schemas.OwnEngagement])
def own_engagements(ctx: MemberOnly) -> list[dict[str, Any]]:
    """USR-14: requests waiting for an answer and the current trainer."""
    return trainers.own_engagements(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id)


@router.post("/engagements/{engagement_id}/accept", response_model=schemas.EngagementOut)
def accept(engagement_id: UUID, body: schemas.SharesIn, ctx: MemberOnly) -> dict[str, Any]:
    engagement = trainers.accept(
        ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, engagement_id=engagement_id, shares=list(body.shares)
    )
    return trainers.describe_engagement(engagement)


@router.post("/engagements/{engagement_id}/decline", response_model=schemas.EngagementOut)
def decline(engagement_id: UUID, ctx: MemberOnly) -> dict[str, Any]:
    engagement = trainers.decline(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, engagement_id=engagement_id)
    return trainers.describe_engagement(engagement)


@router.put("/engagements/{engagement_id}/shares", response_model=schemas.EngagementOut)
def set_shares(engagement_id: UUID, body: schemas.SharesIn, ctx: MemberOnly) -> dict[str, Any]:
    engagement = trainers.set_shares(
        ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, engagement_id=engagement_id, shares=list(body.shares)
    )
    return trainers.describe_engagement(engagement)


@router.post("/engagements/{engagement_id}/end", response_model=schemas.EngagementOut)
def end_engagement(engagement_id: UUID, ctx: TrainerOrMember) -> dict[str, Any]:
    engagement = trainers.end_engagement(
        ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, engagement_id=engagement_id
    )
    return trainers.describe_engagement(engagement)


# --- Assignments and templates (TRN-10 to TRN-13, APP-5) -------------------------------


@router.post("/engagements/{engagement_id}/assignments", response_model=list[schemas.AssignmentOut], status_code=201)
def assign(engagement_id: UUID, body: schemas.AssignIn, ctx: TrainerOnly) -> list[dict[str, Any]]:
    return trainers.assign(
        ctx.session,
        gym_id=ctx.gym_id,
        user_id=ctx.user_id,
        engagement_id=engagement_id,
        items=[item.model_dump() for item in body.items],
        save_as=body.save_as,
    )


@router.delete("/assignments/{assignment_id}", status_code=204)
def remove_assignment(assignment_id: UUID, ctx: TrainerOnly) -> None:
    trainers.remove_item(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, assignment_id=assignment_id)


@router.get("/me/assignments", response_model=schemas.AssignmentList)
def own_assignments(user: CurrentUser) -> dict[str, Any]:
    """APP-5: items from trainers, kept after an engagement ends."""
    return trainers.own_assignments(user.session, user.user_id)


@router.put("/assignments/{assignment_id}/check", response_model=schemas.AssignmentOut)
def check_item(assignment_id: UUID, body: schemas.CheckIn, user: CurrentUser) -> dict[str, Any]:
    return trainers.check_item(
        user.session, user_id=user.user_id, assignment_id=assignment_id, is_done=body.is_done, comment=body.comment
    )


@router.get("/assignment-templates", response_model=list[schemas.AssignmentTemplateOut])
def list_templates(ctx: TrainerOnly) -> list[dict[str, Any]]:
    return trainers.list_templates(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id)


@router.post("/assignment-templates", response_model=schemas.AssignmentTemplateOut, status_code=201)
def create_template(body: schemas.AssignmentTemplateIn, ctx: TrainerOnly) -> dict[str, Any]:
    return trainers.save_template(
        ctx.session,
        gym_id=ctx.gym_id,
        user_id=ctx.user_id,
        template_id=None,
        name=body.name,
        items=[item.model_dump() for item in body.items],
    )


@router.put("/assignment-templates/{template_id}", response_model=schemas.AssignmentTemplateOut)
def replace_template(template_id: UUID, body: schemas.AssignmentTemplateIn, ctx: TrainerOnly) -> dict[str, Any]:
    return trainers.save_template(
        ctx.session,
        gym_id=ctx.gym_id,
        user_id=ctx.user_id,
        template_id=template_id,
        name=body.name,
        items=[item.model_dump() for item in body.items],
    )


@router.delete("/assignment-templates/{template_id}", status_code=204)
def delete_template(template_id: UUID, ctx: TrainerOnly) -> None:
    trainers.delete_template(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, template_id=template_id)


@router.post("/assignment-templates/{template_id}/assign", response_model=schemas.AssignTemplateResult)
def assign_template(template_id: UUID, body: schemas.AssignTemplateIn, ctx: TrainerOnly) -> dict[str, int]:
    return trainers.assign_template(
        ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, template_id=template_id, engagement_ids=body.engagement_ids
    )


# --- Training fees (Release 2: TRN-2, TRN-4 to TRN-6, TRN-8, DSH-4) ---------------------


@router.put("/trainers/{trainer_id}/arrangement", response_model=schemas.TrainerOut)
def set_arrangement(trainer_id: UUID, body: schemas.ArrangementIn, ctx: OwnerOnly) -> dict[str, Any]:
    """TRN-2: what the gym pays this trainer."""
    trainer = trainers.set_arrangement(
        ctx.session,
        gym_id=ctx.gym_id,
        actor_id=ctx.user_id,
        trainer_id=trainer_id,
        arrangement=body.arrangement,
        fixed_monthly_paise=body.fixed_monthly_paise,
        share_percent=body.share_percent,
    )
    return trainers.describe_trainer(trainer)


@router.get("/trainer-collections", response_model=schemas.Collections)
def trainer_collections(ctx: OwnerOnly, month: date) -> dict[str, Any]:
    """DSH-4: training fees collected by each trainer in a month, and what the gym pays them."""
    return trainers.collections(ctx.session, ctx.gym_id, month)


@router.put("/engagements/{engagement_id}/fee", response_model=schemas.TrainingFee)
def set_trainee_fee(engagement_id: UUID, body: schemas.TraineeFeeIn, ctx: TrainerOnly) -> dict[str, Any]:
    """TRN-4: this trainee's fee and period."""
    return trainers.set_trainee_fee(
        ctx.session,
        gym_id=ctx.gym_id,
        user_id=ctx.user_id,
        engagement_id=engagement_id,
        fee_paise=body.fee_paise,
        fee_months=body.fee_months,
        starts_on=body.starts_on,
    )


@router.post("/engagements/{engagement_id}/payments", response_model=schemas.TrainerPaymentOut, status_code=201)
def record_trainer_payment(engagement_id: UUID, body: schemas.TrainerPaymentIn, ctx: TrainerOnly) -> dict[str, Any]:
    """TRN-5: the trainer records a training fee; the amount and period come from the fee."""
    payment = trainers.PaymentIn(body.periods, body.method, body.reference, body.paid_on, body.idempotency_key)
    return trainers.record_payment(
        ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, engagement_id=engagement_id, payment=payment
    )


@router.post("/trainer-payments/{payment_id}/void", response_model=schemas.TrainerPaymentOut)
def void_trainer_payment(payment_id: UUID, body: schemas.VoidIn, ctx: TrainerOnly) -> dict[str, Any]:
    return trainers.void_payment(
        ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, payment_id=payment_id, reason=body.reason
    )


@router.get("/me/training-fees", response_model=list[schemas.TrainingFee])
def own_training_fees(ctx: MemberOnly) -> list[dict[str, Any]]:
    """TRN-8: the member's training fee, apart from the gym fee."""
    return trainers.own_training_fees(ctx.session, ctx.gym_id, ctx.user_id)


# --- Diet plans (Release 2: APP-6) -------------------------------------------------------


@router.post("/engagements/{engagement_id}/diet-plans", response_model=schemas.DietPlanOut, status_code=201)
def save_diet_plan(engagement_id: UUID, body: schemas.DietPlanIn, ctx: TrainerOnly) -> dict[str, Any] | None:
    return trainers.save_plan(
        ctx.session,
        gym_id=ctx.gym_id,
        user_id=ctx.user_id,
        engagement_id=engagement_id,
        meals=[meal.model_dump() for meal in body.meals],
        note=body.note,
    )


@router.get("/me/diet", response_model=schemas.Diet)
def own_diet(user: CurrentUser) -> dict[str, Any]:
    """APP-6: the newest diet plan from a trainer, and the person's own food answers."""
    return trainers.own_diet(user.session, user.user_id)


@router.put("/me/diet-preferences", response_model=schemas.DietPreferences)
def save_diet_preferences(body: schemas.DietPreferencesIn, user: CurrentUser) -> dict[str, Any] | None:
    return trainers.save_preferences(
        user.session,
        user.user_id,
        food_preference=body.food_preference,
        allergies=body.allergies,
        foods_avoided=body.foods_avoided,
        health_consent=body.health_consent,
    )
