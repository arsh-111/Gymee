"""The exercise library and weekly templates (EXL-1 to EXL-13, USR-10, APP-7).

Rule 7: an exercise stays hidden until a qualified trainer approves it. Row-level security
enforces this too: outside the platform and reviewer scopes, only approved rows exist.
A correction to an approved exercise waits in `draft`; people keep seeing the approved
version until a trainer approves the change (EXL-8, EXL-9).
"""

from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError, not_found
from app.core.ids import new_id
from app.modules.audit import service as audit
from app.modules.training.content import ExerciseContent, TemplateContent
from app.modules.training.library import EXERCISES, TEMPLATES
from app.modules.training.models import Exercise, ScheduleTemplate
from app.modules.training.rules import LibraryItem, TemplateInfo

SIMILAR_LIMIT = 6


def summary(row: Exercise) -> dict[str, Any]:
    content = row.content
    return {
        "slug": row.slug,
        "name": content["name"],
        "body_part": content["body_part"],
        "pattern": content["pattern"],
        "level": content["level"],
        "equipment": content["equipment"],
        "unit": content["unit"],
        "muscles_main": content["muscles_main"],
        "muscles_helper": content["muscles_helper"],
    }


def _matches(content: dict[str, Any], *, body_part: str | None, muscle: str | None, equipment: str | None) -> bool:
    return (
        (body_part is None or content["body_part"] == body_part)
        and (muscle is None or muscle in content["muscles_main"] + content["muscles_helper"])
        and (equipment is None or equipment in content["equipment"])
    )


def approved_rows(session: Session) -> list[Exercise]:
    return list(session.scalars(select(Exercise).where(Exercise.status == "approved").order_by(Exercise.slug)))


def list_approved(
    session: Session,
    *,
    body_part: str | None = None,
    muscle: str | None = None,
    equipment: str | None = None,
    query: str | None = None,
) -> list[dict[str, Any]]:
    """EXL-6: approved exercises, filtered by body part, muscle, equipment and name."""
    words = (query or "").strip().lower()
    return [
        summary(row)
        for row in approved_rows(session)
        if _matches(row.content, body_part=body_part, muscle=muscle, equipment=equipment)
        and words in row.content["name"].lower()
    ]


def similar_to(row: Exercise, rows: list[Exercise]) -> list[dict[str, Any]]:
    """EXL-6: exercises to swap in. Same movement first, then the same body part working
    the same main muscle."""
    mine = row.content
    main = set(mine["muscles_main"])

    def closeness(other: Exercise) -> tuple[int, int, str]:
        theirs = other.content
        shared = len(main & set(theirs["muscles_main"]))
        return (0 if theirs["pattern"] == mine["pattern"] else 1, -shared, other.slug)

    candidates = [
        other
        for other in rows
        if other.slug != row.slug
        and (
            other.content["pattern"] == mine["pattern"]
            or (other.content["body_part"] == mine["body_part"] and main & set(other.content["muscles_main"]))
        )
    ]
    return [summary(other) for other in sorted(candidates, key=closeness)[:SIMILAR_LIMIT]]


def get_approved(session: Session, slug: str) -> dict[str, Any]:
    """EXL-2 to EXL-4, EXL-11: one approved exercise with everything the player needs.
    Raises 404 not_found for unknown and not yet approved exercises alike."""
    rows = approved_rows(session)
    row = next((r for r in rows if r.slug == slug), None)
    if row is None:
        raise not_found("exercise")
    return {"slug": row.slug, "version": row.version, "content": row.content, "similar": similar_to(row, rows)}


def library_items(session: Session) -> list[LibraryItem]:
    """The approved library as the schedule rules see it (USR-10: reviewed exercises only)."""
    return [
        LibraryItem(
            slug=row.slug,
            body_part=row.content["body_part"],
            pattern=row.content["pattern"],
            level=row.content["level"],
            equipment=tuple(row.content["equipment"]),
            unit=row.content["unit"],
            stresses=tuple(row.content["stresses"]),
        )
        for row in approved_rows(session)
    ]


def approved_templates(session: Session) -> list[ScheduleTemplate]:
    query = select(ScheduleTemplate).where(ScheduleTemplate.status == "approved").order_by(ScheduleTemplate.slug)
    return list(session.scalars(query))


def template_infos(templates: list[ScheduleTemplate]) -> list[TemplateInfo]:
    return [
        TemplateInfo(slug=t.slug, days_per_week=t.content["days_per_week"], experience=tuple(t.content["experience"]))
        for t in templates
    ]


def describe_template(row: ScheduleTemplate) -> dict[str, Any]:
    return {"slug": row.slug, "status": row.status, **row.content}


def review_list(session: Session) -> dict[str, list[dict[str, Any]]]:
    """EXL-8: everything waiting for a trainer: new exercises, corrections to approved ones,
    and templates. Platform administrator or reviewer scope only."""
    exercises = session.scalars(
        select(Exercise).where((Exercise.status == "waiting") | Exercise.draft.is_not(None)).order_by(Exercise.slug)
    )
    templates = session.scalars(
        select(ScheduleTemplate).where(ScheduleTemplate.status == "waiting").order_by(ScheduleTemplate.slug)
    )
    return {
        "exercises": [
            {
                "slug": row.slug,
                "status": row.status,
                "is_correction": row.draft is not None,
                "version": row.version,
                "content": row.draft if row.draft is not None else row.content,
            }
            for row in exercises
        ],
        "templates": [describe_template(row) for row in templates],
    }


def _checked(content: dict[str, Any]) -> dict[str, Any]:
    try:
        return ExerciseContent.model_validate(content).model_dump(by_alias=True)
    except ValidationError as exc:
        raise AppError(
            "invalid_input", f"The exercise does not match the schema: {exc.errors()[0]['msg']}", 422
        ) from exc


def save_correction(session: Session, *, slug: str, content: dict[str, Any], actor_user_id: UUID) -> dict[str, Any]:
    """EXL-9: the platform administrator adds an exercise or corrects one, without a release.
    A new or waiting exercise takes the content directly; an approved one keeps showing its
    approved version and holds the correction as a draft until a trainer approves it.
    Raises 422 invalid_input when the content does not match the schema."""
    checked = _checked(content)
    row = session.scalar(select(Exercise).where(Exercise.slug == slug).with_for_update())
    now = clock.now()
    if row is None:
        row = Exercise(id=new_id(), slug=slug, content=checked, status="waiting", updated_at=now, version=1)
        session.add(row)
    elif row.status == "waiting":
        row.content, row.updated_at, row.version = checked, now, row.version + 1
    else:
        row.draft, row.updated_at = checked, now
    session.flush()
    audit.record(
        session,
        gym_id=None,
        actor_user_id=actor_user_id,
        action="exercise.corrected",
        entity="exercise",
        entity_id=row.id,
        after={"slug": slug, "status": row.status, "is_draft": row.draft is not None},
    )
    return {"slug": row.slug, "status": row.status, "is_correction": row.draft is not None, "version": row.version}


def approve_exercise(session: Session, *, slug: str, reviewer_id: UUID) -> dict[str, Any]:
    """EXL-8: a reviewer approves a waiting exercise or a waiting correction. Records who
    and when, and audits it. Raises 404 not_found, or 409 nothing_to_approve."""
    row = session.scalar(select(Exercise).where(Exercise.slug == slug).with_for_update())
    if row is None:
        raise not_found("exercise")
    if row.status == "approved" and row.draft is None:
        raise AppError("nothing_to_approve", "This exercise has nothing waiting for approval.", 409)
    if row.draft is not None:
        row.content, row.draft, row.version = row.draft, None, row.version + 1
    row.status, row.approved_by, row.approved_at = "approved", reviewer_id, clock.now()
    row.updated_at = row.approved_at
    session.flush()
    audit.record(
        session,
        gym_id=None,
        actor_user_id=reviewer_id,
        action="exercise.approved",
        entity="exercise",
        entity_id=row.id,
        after={"slug": slug, "version": row.version},
    )
    return {"slug": row.slug, "status": row.status, "is_correction": False, "version": row.version}


def approve_template(session: Session, *, slug: str, reviewer_id: UUID) -> dict[str, Any]:
    """USR-10, APP-7: a reviewer approves a weekly template. Raises 404 or 409."""
    row = session.scalar(select(ScheduleTemplate).where(ScheduleTemplate.slug == slug).with_for_update())
    if row is None:
        raise not_found("template")
    if row.status == "approved":
        raise AppError("nothing_to_approve", "This template is already approved.", 409)
    row.status, row.approved_by, row.approved_at = "approved", reviewer_id, clock.now()
    session.flush()
    audit.record(
        session,
        gym_id=None,
        actor_user_id=reviewer_id,
        action="template.approved",
        entity="schedule_template",
        entity_id=row.id,
        after={"slug": slug},
    )
    return describe_template(row)


def load_library(session: Session) -> dict[str, int]:
    """B10: store the library shipped with the code as waiting for approval. Running it
    again changes nothing (rule 4); changed content of an approved exercise becomes a
    draft for a trainer to approve, never a silent change. Platform scope only."""
    counts = {"added": 0, "updated": 0, "drafted": 0}
    now = clock.now()
    for item in EXERCISES:
        content = _checked(item["content"])
        row = session.scalar(select(Exercise).where(Exercise.slug == item["slug"]))
        if row is None:
            session.add(Exercise(id=new_id(), slug=item["slug"], content=content, updated_at=now, version=1))
            counts["added"] += 1
        elif row.status == "waiting" and row.content != content:
            row.content, row.updated_at, row.version = content, now, row.version + 1
            counts["updated"] += 1
        elif row.status == "approved" and content not in (row.content, row.draft):
            row.draft, row.updated_at = content, now
            counts["drafted"] += 1
    for item in TEMPLATES:
        template = TemplateContent.model_validate(item["content"]).model_dump()
        existing = session.scalar(select(ScheduleTemplate).where(ScheduleTemplate.slug == item["slug"]))
        if existing is None:
            session.add(ScheduleTemplate(id=new_id(), slug=item["slug"], content=template, updated_at=now))
            counts["added"] += 1
        elif existing.status == "waiting" and existing.content != template:
            existing.content, existing.updated_at = template, now
            counts["updated"] += 1
    session.flush()
    return counts
