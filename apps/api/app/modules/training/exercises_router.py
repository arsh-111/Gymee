"""The exercise library for everyone, and the review screens for trainers (EXL-1 to EXL-13)."""

from typing import Annotated, Any

from fastapi import APIRouter, Path, Query

from app.core.context import CurrentUser, LibraryStaff, PlatformAdmin, Reviewer
from app.modules.training import exercises, schemas
from app.modules.training.content import BodyPart, Muscle
from app.modules.training.content import Equipment as LibraryEquipment

router = APIRouter(tags=["exercises"])

SlugPath = Annotated[str, Path(pattern=r"^[a-z0-9-]+$", max_length=80)]


@router.get("/exercises", response_model=list[schemas.ExerciseSummary])
def list_exercises(
    user: CurrentUser,
    body_part: BodyPart | None = None,
    muscle: Muscle | None = None,
    equipment: LibraryEquipment | None = None,
    query: Annotated[str | None, Query(max_length=60)] = None,
) -> list[dict[str, Any]]:
    """EXL-1, EXL-12: approved exercises only, filtered and searched by name."""
    return exercises.list_approved(user.session, body_part=body_part, muscle=muscle, equipment=equipment, query=query)


@router.get("/exercises/{slug}", response_model=schemas.ExerciseDetail)
def read_exercise(slug: SlugPath, user: CurrentUser) -> dict[str, Any]:
    """EXL-2 to EXL-4, EXL-11: one approved exercise with its movement and similar ones."""
    return exercises.get_approved(user.session, slug)


@router.get("/review/library", response_model=schemas.ReviewList)
def review_library(user: LibraryStaff) -> dict[str, Any]:
    """EXL-8: what waits for a trainer's approval."""
    return exercises.review_list(user.session)


@router.put("/platform/exercises/{slug}", response_model=schemas.LibraryChange)
def correct_exercise(slug: SlugPath, body: schemas.CorrectionIn, user: PlatformAdmin) -> dict[str, Any]:
    """EXL-9: add or correct an exercise; it waits for a trainer before anyone sees it."""
    content = body.content.model_dump(by_alias=True)
    return exercises.save_correction(user.session, slug=slug, content=content, actor_user_id=user.user_id)


@router.post("/review/exercises/{slug}/approve", response_model=schemas.LibraryChange)
def approve_exercise(slug: SlugPath, user: Reviewer) -> dict[str, Any]:
    """EXL-8, rule 7: only a qualified trainer makes an exercise visible."""
    return exercises.approve_exercise(user.session, slug=slug, reviewer_id=user.user_id)


@router.post("/review/templates/{slug}/approve", response_model=schemas.TemplateOut)
def approve_template(slug: SlugPath, user: Reviewer) -> dict[str, Any]:
    return exercises.approve_template(user.session, slug=slug, reviewer_id=user.user_id)
