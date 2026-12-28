"""Assignments and templates (TRN-10 to TRN-13, APP-5, EXL-7).

An assignment is one exercise (on a weekday, due on its coming date) or one task (with a
due date) from a trainer to an active trainee. It is part of the person's history and
stays when the engagement ends; the trainer sees it only while the engagement is active,
which the database policies enforce as well (B4).
"""

from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError, conflict, not_found
from app.core.ids import new_id
from app.core.settings import get_settings
from app.modules.gyms import service as gyms
from app.modules.identity import service as identity
from app.modules.members import service as members
from app.modules.messages import service as messages
from app.modules.trainers import profiles, rules
from app.modules.trainers.models import Assignment, AssignmentTemplate, Engagement, Trainer
from app.modules.training import service as training


def _history_start(today: date) -> date:
    return today - timedelta(weeks=get_settings().ASSIGNMENT_HISTORY_WEEKS)


def describe(row: Assignment, names: dict[str, str], today: date) -> dict[str, Any]:
    return {
        "id": row.id,
        "engagement_id": row.engagement_id,
        "trainer_name": row.trainer_name,
        "kind": row.kind,
        "exercise": row.exercise,
        "exercise_name": names.get(row.exercise) if row.exercise else None,
        "sets": row.sets,
        "reps": row.reps,
        "seconds": row.seconds,
        "weight_g": row.weight_g,
        "title": row.title,
        "note": row.note,
        "due_on": row.due_on,
        "state": rules.item_state(row.due_on, row.done_at is not None, today),
        "done_at": row.done_at,
        "comment": row.comment,
    }


def _gym_today(session: Session, gym_id: UUID) -> date:
    return clock.today_in(gyms.get_gym(session, gym_id).timezone)


def active_engagement(session: Session, gym_id: UUID, trainer: Trainer, engagement_id: UUID) -> Engagement:
    """The trainer's own active engagement. Raises not_found for anything else, so a
    trainer cannot learn that someone else's trainee exists."""
    engagement = session.get(Engagement, engagement_id)
    if (
        engagement is None
        or engagement.gym_id != gym_id
        or engagement.trainer_id != trainer.id
        or engagement.status != "active"
    ):
        raise not_found("engagement")
    return engagement


def _check_exercises(session: Session, items: Iterable[dict[str, Any]]) -> dict[str, str]:
    """EXL-8: only approved exercises can be assigned. Returns the names by slug."""
    names = training.approved_exercise_names(session)
    for item in items:
        if item.get("exercise") is not None and item["exercise"] not in names:
            raise AppError("unknown_exercise", "Choose an exercise from the library.", 422, "exercise")
    return names


def _new_rows(
    engagement: Engagement, trainer: Trainer, items: list[dict[str, Any]], today: date, batch_id: UUID
) -> list[Assignment]:
    rows = []
    for item in items:
        is_exercise = item["kind"] == "exercise"
        due_on = rules.next_weekday(today, item["weekday"]) if is_exercise else item["due_on"]
        if due_on < today:
            raise AppError("due_in_past", "Choose today or a later date.", 422, "due_on")
        rows.append(
            Assignment(
                id=new_id(),
                gym_id=engagement.gym_id,
                engagement_id=engagement.id,
                user_id=engagement.user_id,
                trainer_name=trainer.name,
                kind=item["kind"],
                exercise=item.get("exercise") if is_exercise else None,
                sets=item.get("sets") if is_exercise else None,
                reps=item.get("reps") if is_exercise else None,
                seconds=item.get("seconds") if is_exercise else None,
                weight_g=item.get("weight_g") if is_exercise else None,
                title=None if is_exercise else item["title"].strip(),
                note=(item.get("note") or "").strip() or None,
                due_on=due_on,
                batch_id=batch_id,
            )
        )
    return rows


def _tell_trainee(session: Session, engagement: Engagement, trainer: Trainer, count: int, today: date) -> None:
    """TRN-12: the trainee is told at most once a day per trainer, however many items or
    batches; the app shows them all."""
    member = members.get_member(session, engagement.gym_id, engagement.member_id)
    messages.notify_member(
        session,
        gym_id=engagement.gym_id,
        member_id=member.id,
        mobile=member.mobile,
        name=member.name,
        template="assignment_added",
        params={"trainer_name": trainer.name, "count": str(count)},
        dedupe_key=f"assignment:{engagement.id}:{today.isoformat()}",
    )


def assign(
    session: Session,
    *,
    gym_id: UUID,
    user_id: UUID,
    engagement_id: UUID,
    items: list[dict[str, Any]],
    save_as: str | None = None,
) -> list[dict[str, Any]]:
    """TRN-10, TRN-11: the trainer gives an active trainee exercises and tasks; the
    trainee is told (TRN-12). With `save_as`, the exercises are also kept as a template
    (TRN-13). Raises 404 unless the engagement is the trainer's and active, 422
    unknown_exercise or due_in_past."""
    trainer = profiles.own_trainer(session, gym_id, user_id)
    engagement = active_engagement(session, gym_id, trainer, engagement_id)
    names = _check_exercises(session, items)
    today = _gym_today(session, gym_id)
    batch_id = new_id()
    rows = _new_rows(engagement, trainer, items, today, batch_id)
    session.add_all(rows)
    if save_as:
        exercises = [_template_item(i) for i in items if i["kind"] == "exercise"]
        if exercises:
            _store_template(session, trainer, None, save_as, exercises)
    _tell_trainee(session, engagement, trainer, len(rows), today)
    session.flush()
    return [describe(r, names, today) for r in rows]


def _rows_of(session: Session, engagement_ids: list[UUID], since: date) -> list[Assignment]:
    if not engagement_ids:
        return []
    return list(
        session.scalars(
            select(Assignment)
            .where(Assignment.engagement_id.in_(engagement_ids), Assignment.due_on >= since)
            .order_by(Assignment.due_on, Assignment.created_at)
        )
    )


def for_engagement(session: Session, gym_id: UUID, engagement_id: UUID) -> dict[str, Any]:
    """TRN-12: what the trainee did and missed in the last weeks, and what is coming."""
    today = _gym_today(session, gym_id)
    rows = _rows_of(session, [engagement_id], _history_start(today))
    names = training.approved_exercise_names(session)
    items = [describe(r, names, today) for r in rows]
    return {"items": items, "progress": rules.progress(i["state"] for i in items)}


def progress_by_engagement(session: Session, gym_id: UUID, engagement_ids: list[UUID]) -> dict[UUID, dict[str, int]]:
    """Done, missed and to do per trainee, for the trainer's list."""
    today = _gym_today(session, gym_id)
    states: dict[UUID, list[str]] = {e: [] for e in engagement_ids}
    for row in _rows_of(session, engagement_ids, _history_start(today)):
        states[row.engagement_id].append(rules.item_state(row.due_on, row.done_at is not None, today))
    return {e: rules.progress(s) for e, s in states.items()}


def own_assignments(session: Session, user_id: UUID) -> dict[str, Any]:
    """APP-5: the person's items from every trainer, from the last weeks onwards, in
    date order. Kept after an engagement ends or the person leaves the gym."""
    today = clock.today_in(get_settings().PERSONAL_TIMEZONE)
    rows = session.scalars(
        select(Assignment)
        .where(Assignment.user_id == user_id, Assignment.due_on >= _history_start(today))
        .order_by(Assignment.due_on, Assignment.created_at)
    )
    names = training.approved_exercise_names(session)
    items = [describe(r, names, today) for r in rows]
    return {"items": items, "progress": rules.progress(i["state"] for i in items)}


def check_item(
    session: Session, *, user_id: UUID, assignment_id: UUID, is_done: bool, comment: str | None
) -> dict[str, Any]:
    """TRN-12: the trainee ticks an item off, or un-ticks it, with an optional comment.
    Ticking twice keeps the first time. Raises not_found for someone else's item."""
    row = session.get(Assignment, assignment_id, with_for_update=True)
    if row is None or row.user_id != user_id:
        raise not_found("assignment")
    row.done_at = (row.done_at or clock.now()) if is_done else None
    if comment is not None:
        row.comment = comment.strip() or None
    today = clock.today_in(get_settings().PERSONAL_TIMEZONE)
    return describe(row, training.approved_exercise_names(session), today)


def remove_item(session: Session, *, gym_id: UUID, user_id: UUID, assignment_id: UUID) -> None:
    """The trainer takes back an item the trainee has not done. Done items stay as the
    trainee's history. Raises not_found, 409 already_done."""
    trainer = profiles.own_trainer(session, gym_id, user_id)
    row = session.get(Assignment, assignment_id, with_for_update=True)
    if row is None or row.gym_id != gym_id:
        raise not_found("assignment")
    active_engagement(session, gym_id, trainer, row.engagement_id)
    if row.done_at is not None:
        raise conflict("already_done", "The trainee has done this, so it stays in their history.")
    session.delete(row)


# --- Templates (TRN-13) ---------------------------------------------------------------


def _template_item(item: dict[str, Any]) -> dict[str, Any]:
    keys = ("exercise", "sets", "reps", "seconds", "weight_g", "weekday", "note")
    return {key: item.get(key) for key in keys}


def _store_template(
    session: Session, trainer: Trainer, row: AssignmentTemplate | None, name: str, items: list[dict[str, Any]]
) -> AssignmentTemplate:
    if row is None:
        row = AssignmentTemplate(id=new_id(), gym_id=trainer.gym_id, trainer_id=trainer.id, name="", items=[])
        session.add(row)
    row.name, row.items, row.updated_at = name.strip(), items, clock.now()
    return row


def describe_template(row: AssignmentTemplate, names: dict[str, str]) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "items": [{**item, "exercise_name": names.get(item["exercise"], "")} for item in row.items],
        "updated_at": row.updated_at,
    }


def _own_template(session: Session, gym_id: UUID, trainer: Trainer, template_id: UUID) -> AssignmentTemplate:
    row = session.get(AssignmentTemplate, template_id, with_for_update=True)
    if row is None or row.gym_id != gym_id or row.trainer_id != trainer.id:
        raise not_found("template")
    return row


def list_templates(session: Session, *, gym_id: UUID, user_id: UUID) -> list[dict[str, Any]]:
    trainer = profiles.own_trainer(session, gym_id, user_id)
    rows = session.scalars(
        select(AssignmentTemplate)
        .where(AssignmentTemplate.gym_id == gym_id, AssignmentTemplate.trainer_id == trainer.id)
        .order_by(AssignmentTemplate.name)
    )
    names = training.approved_exercise_names(session)
    return [describe_template(r, names) for r in rows]


def save_template(
    session: Session,
    *,
    gym_id: UUID,
    user_id: UUID,
    template_id: UUID | None,
    name: str,
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    """TRN-13: create a template, or replace one of the trainer's own. Raises 422
    unknown_exercise, not_found for another trainer's template."""
    trainer = profiles.own_trainer(session, gym_id, user_id)
    names = _check_exercises(session, items)
    row = _own_template(session, gym_id, trainer, template_id) if template_id else None
    row = _store_template(session, trainer, row, name, [_template_item(i) for i in items])
    session.flush()
    return describe_template(row, names)


def delete_template(session: Session, *, gym_id: UUID, user_id: UUID, template_id: UUID) -> None:
    trainer = profiles.own_trainer(session, gym_id, user_id)
    session.delete(_own_template(session, gym_id, trainer, template_id))


def assign_template(
    session: Session, *, gym_id: UUID, user_id: UUID, template_id: UUID, engagement_ids: list[UUID]
) -> dict[str, int]:
    """TRN-13: give a template's exercises to several trainees at once, each due on its
    coming weekday; each trainee is told once. Raises not_found if any engagement is not
    the trainer's and active, so nothing is half assigned."""
    trainer = profiles.own_trainer(session, gym_id, user_id)
    template = _own_template(session, gym_id, trainer, template_id)
    engagements = [active_engagement(session, gym_id, trainer, e) for e in dict.fromkeys(engagement_ids)]
    _check_exercises(session, template.items)
    today = _gym_today(session, gym_id)
    items = [{**item, "kind": "exercise"} for item in template.items]
    count = 0
    for engagement in engagements:
        batch_id = new_id()
        rows = _new_rows(engagement, trainer, items, today, batch_id)
        session.add_all(rows)
        _tell_trainee(session, engagement, trainer, len(rows), today)
        count += len(rows)
    return {"trainees": len(engagements), "items": count}


# --- The person's data (USR-15) --------------------------------------------------------


@identity.privacy.exports("trainer_assignments")
def _export_assignments(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    rows = session.scalars(select(Assignment).where(Assignment.user_id == user_id).order_by(Assignment.due_on))
    names = training.approved_exercise_names(session)
    today = clock.today_in(get_settings().PERSONAL_TIMEZONE)
    return [describe(r, names, today) for r in rows]


def delete_own_assignments(session: Session, user_id: UUID) -> None:
    """USR-15: the person deletes their training data, trainer items included."""
    session.execute(delete(Assignment).where(Assignment.user_id == user_id))


identity.privacy.erases(delete_own_assignments)
