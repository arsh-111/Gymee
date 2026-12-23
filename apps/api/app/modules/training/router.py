from fastapi import APIRouter

from app.core.context import CurrentUser
from app.modules.training import schemas
from app.modules.training import service as training

router = APIRouter(tags=["training"])


@router.get("/training/profile", response_model=schemas.FitnessProfileOut | None)
def read_profile(user: CurrentUser) -> schemas.FitnessProfileOut | None:
    """USR-10: the five answers, or null before they are given. The person's own only."""
    profile = training.own_profile(user.session, user.user_id)
    return schemas.FitnessProfileOut.model_validate(profile) if profile else None


@router.put("/training/profile", response_model=schemas.FitnessProfileOut)
def save_profile(body: schemas.FitnessProfileIn, user: CurrentUser) -> schemas.FitnessProfileOut:
    answers = body.model_dump(exclude={"health_consent"})
    profile = training.save_profile(
        user.session, user_id=user.user_id, answers=answers, health_consent=body.health_consent
    )
    return schemas.FitnessProfileOut.model_validate(profile)


@router.put("/training/health-consent", status_code=204)
def set_health_consent(body: schemas.HealthConsentIn, user: CurrentUser) -> None:
    """B11: give or withdraw consent for health answers; withdrawing erases them."""
    training.set_health_consent(user.session, user.user_id, body.is_given)


@router.post("/me/training-data/delete", status_code=204)
def delete_training_data(user: CurrentUser) -> None:
    """USR-15: erase the person's training data and keep the account."""
    training.delete_training_data(user.session, user.user_id)
