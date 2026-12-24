"""Sample gym, people and exercises for development (`make seed`). Never for production.

Safe to run again: everything is looked up before it is created. Sign-in codes appear
in the development inbox at http://localhost:3000/dev/inbox.
"""

import io
from datetime import datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from PIL import Image
from sqlalchemy import update

from app.core.clock import clock
from app.core.db import acting_as_user, scoped_session, set_scope
from app.core.logging import configure_logging, get_logger
from app.core.settings import get_settings
from app.modules.attendance import service as attendance
from app.modules.gyms import service as gyms
from app.modules.identity import service as identity
from app.modules.identity.models import User
from app.modules.members import ledger_import
from app.modules.members import service as members
from app.modules.plans import service as plans
from app.modules.trainers import service as trainers
from app.modules.training import exercises

log = get_logger("seed")

# Development sign-ins. Sample values only; README.md lists them.
PLATFORM_ADMIN = ("Platform Admin", "+919800000001")
OWNER = ("Vikram Rao", "+919800000002", "owner-pass-1")
FRONT_DESK = ("Priya Shah", "+919800000003", "desk-pass-1")
SECOND_OWNER = ("Asha Kulkarni", "+919800000010", "owner-pass-2")
MEMBER = ("Rohan Mehta", "+919800000004")
# Stands in for the qualified trainer who must review the library before launch (EXL-8).
# Accounts use numbers no sample member has, so joining a gym never matches a stranger.
DEMO_TRAINER = ("Demo Trainer (development only)", "+919800000011")
PERSONAL_USER = ("Neha Joshi", "+919800000012")
GYM_TRAINER = ("Arjun Patil", "+919800000013")
TRAINER_DETAILS = {
    "introduction": "Strength and mobility coach. I build plans around your week.",
    "experience_years": 6,
    "languages": ["Marathi", "Hindi", "English"],
    "available_hours": "Mon to Sat, 6-10 am and 5-9 pm",
    "gender": "male",
    "emergency_name": "Sunita Patil",
    "emergency_mobile": "+919800000098",
}
GYM_DETAILS = {
    "address": "14 FC Road, Shivajinagar",
    "contact_number": "+919800000099",
    "receipt_name": "Iron House Fitness",
    "receipt_prefix": "IH",
}


def ensure_user(name: str, mobile: str, password: str | None = None, *, platform_admin: bool = False) -> UUID:
    with scoped_session(scope="platform") as session:
        user_id = identity.find_user_id(session, mobile)
        if user_id is None:
            user_id = identity.create_user(session, mobile=mobile, name=name, password=password)
            identity.record_consent(session, user_id, "privacy_notice")
        if platform_admin:
            with acting_as_user(session, user_id):
                session.execute(update(User).where(User.id == user_id).values(is_platform_admin=True))
    return user_id


def ensure_gym(code: str, name: str, city: str, owner: tuple[str, str, str]) -> UUID:
    owner_id = ensure_user(owner[0], owner[1], owner[2])
    with scoped_session(scope="platform") as session:
        result = gyms.register_gym(
            session,
            code=code,
            name=name,
            city=city,
            state="Maharashtra",
            owner_name=owner[0],
            owner_mobile=owner[1],
            actor_user_id=None,
        )
        set_scope(session, gym_id=result.gym_id)
        gyms.grant_role(session, gym_id=result.gym_id, user_id=owner_id, role="owner", name=owner[0], mobile=owner[1])
    return result.gym_id


def ensure_role(gym_id: UUID, user_id: UUID, role: str, name: str, mobile: str) -> None:
    with scoped_session(gym_id=gym_id) as session:
        gyms.grant_role(session, gym_id=gym_id, user_id=user_id, role=role, name=name, mobile=mobile)


def ensure_default_plans(gym_id: UUID) -> None:
    """For databases seeded before plans existed; new gyms get them at registration."""
    with scoped_session(gym_id=gym_id) as session:
        if not plans.list_plans(session, gym_id, include_unpriced=True):
            plans.create_default_plans(session, gym_id)


def ensure_setup(gym_id: UUID, owner_id: UUID) -> None:
    """A finished setup checklist, so members can be added straight away."""
    ensure_default_plans(gym_id)
    with scoped_session(gym_id=gym_id, user_id=owner_id) as session:
        current = gyms.read_gym_settings(session, gym_id)
        if not current["address"]:
            gyms.update_settings(
                session, gym_id=gym_id, actor_id=owner_id, version=current["version"], changes=GYM_DETAILS
            )
        if current.get("latitude") is None:
            # A sample point, so location check-in can be tried with a browser's fake location.
            gyms.set_location(
                session,
                gym_id=gym_id,
                actor_id=owner_id,
                latitude=SAMPLE_LOCATION[0],
                longitude=SAMPLE_LOCATION[1],
                radius_m=100,
                is_on=True,
            )
        gyms.refresh_setup_status(session, gym_id)


SAMPLE_LOCATION = (18.5204, 73.8567)


def sample_ledger() -> bytes:
    """Members in every status, with dates relative to today so the sample never goes stale."""
    today = clock.now().date()

    def day(offset: int) -> str:
        return (today + timedelta(days=offset)).strftime("%d/%m/%Y")

    rows = [
        (MEMBER[0], MEMBER[1], day(-30), day(60), ""),
        ("Sneha Joshi", "+919800000005", day(-20), day(70), "500"),
        ("Amit Desai", "+919800000006", day(-85), day(4), ""),
        ("Kavita Nair", "+919800000007", day(-95), day(-5), ""),
        ("Farhan Shaikh", "+919800000008", day(-140), day(-50), ""),
        ("Meera Iyer", "+919800000009", day(-10), day(80), ""),
    ]
    lines = ["name,mobile,plan_months,starts_on,ends_on,balance_rupees"]
    lines += [f"{name},{mobile},3,{start},{end},{balance}" for name, mobile, start, end, balance in rows]
    return "\n".join(lines).encode()


def ensure_members(gym_id: UUID, owner_id: UUID) -> None:
    with scoped_session(gym_id=gym_id, user_id=owner_id) as session:
        ledger_import.import_rows(
            session, gym_id=gym_id, actor_id=owner_id, filename="seed.csv", content=sample_ledger()
        )
    member_user = ensure_user(*MEMBER)
    ensure_role(gym_id, member_user, "member", MEMBER[0], MEMBER[1])
    with scoped_session(gym_id=gym_id) as session:
        record = members.find_member_by_mobile(session, gym_id, MEMBER[1])
        if record is not None:
            members.link_account(session, gym_id=gym_id, member_id=record.id, user_id=member_user)


# Members who come regularly: mobile, arrival time, minutes stayed, every how many days.
REGULARS = (
    (MEMBER[1], time(6, 30), 70, 1),
    ("+919800000005", time(7, 45), 50, 2),
    ("+919800000006", time(18, 30), 95, 3),
)


def ensure_visits(gym_id: UUID, desk_id: UUID) -> None:
    """Two weeks of visits with leaving times, so the owner's analytics and the member's
    progress show time in the gym. Runs once: skipped when these members have visits."""
    with scoped_session(gym_id=gym_id) as session:
        zone = ZoneInfo(gyms.get_gym(session, gym_id).timezone)
        today = clock.now().astimezone(zone).date()
        regulars = []
        for mobile, arrives, stays, every in REGULARS:
            record = members.find_member_by_mobile(session, gym_id, mobile)
            if record is not None:
                regulars.append((record.id, arrives, stays, every))
        ids = {member_id for member_id, *_ in regulars}
        if any(v.member_id in ids for v in attendance.visit_times(session, gym_id, today - timedelta(days=14), today)):
            return
    try:
        for days_ago in range(14, 0, -1):
            day = today - timedelta(days=days_ago)
            if day.weekday() == 6:  # The sample gym is closed on Sundays.
                continue
            for member_id, arrives, stays, every in regulars:
                if days_ago % every:
                    continue
                arrived = datetime.combine(day, arrives, zone)
                # The clock is set to each past moment, as the desk would have recorded it.
                clock.freeze(arrived)
                with scoped_session(gym_id=gym_id, user_id=desk_id) as session:
                    attendance.check_in_by_staff(
                        session,
                        gym_id=gym_id,
                        member_id=member_id,
                        actor_id=desk_id,
                        actor_name=FRONT_DESK[0],
                        client_key=f"seed-visit-{member_id}-{day}",
                    )
                clock.freeze(arrived + timedelta(minutes=stays + days_ago % 4 * 5))
                with scoped_session(gym_id=gym_id, user_id=desk_id) as session:
                    attendance.check_out_by_staff(session, gym_id=gym_id, member_id=member_id, actor_name=FRONT_DESK[0])
    finally:
        clock.unfreeze()


def ensure_library() -> None:
    """Load the library and approve it as the demo trainer, so development shows exercises.
    Production approval is a real trainer's job (EXL-8); this never runs there."""
    trainer_id = ensure_user(*DEMO_TRAINER)
    with scoped_session(scope="platform") as session:
        with acting_as_user(session, trainer_id):
            session.execute(update(User).where(User.id == trainer_id).values(is_exercise_reviewer=True))
        counts = exercises.load_library(session)
    with scoped_session(user_id=trainer_id, scope="reviewer") as session:
        waiting = exercises.review_list(session)
        for item in waiting["exercises"]:
            exercises.approve_exercise(session, slug=item["slug"], reviewer_id=trainer_id)
        for template in waiting["templates"]:
            exercises.approve_template(session, slug=template["slug"], reviewer_id=trainer_id)
    log.info("library loaded %s, approved %d exercises", counts, len(waiting["exercises"]))


def sample_photo() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (256, 256), (38, 92, 76)).save(buffer, format="JPEG")
    return buffer.getvalue()


def ensure_trainer(gym_id: UUID, owner_id: UUID) -> None:
    """A gym trainer with finished details who trains Rohan; Rohan shares his plan and
    measurements and has this week's items (TRN-3, TRN-9 to TRN-12, USR-14). Runs once."""
    trainer_user = ensure_user(*GYM_TRAINER)
    ensure_role(gym_id, trainer_user, "trainer", GYM_TRAINER[0], GYM_TRAINER[1])
    with scoped_session(gym_id=gym_id, user_id=owner_id) as session:
        if trainers.find_own_trainer(session, gym_id, trainer_user) is not None:
            return
        today = clock.today_in(gyms.get_gym(session, gym_id).timezone)
        trainer, _ = trainers.add_trainer(
            session,
            gym_id=gym_id,
            actor_id=owner_id,
            name=GYM_TRAINER[0],
            mobile=GYM_TRAINER[1],
            speciality="Strength and mobility",
            joined_on=today - timedelta(days=90),
        )
        trainer.user_id = trainer_user  # In development the invitation counts as accepted.
    with scoped_session(gym_id=gym_id, user_id=trainer_user) as session:
        version = trainers.own_trainer(session, gym_id, trainer_user).version
        trainers.save_own_profile(
            session, gym_id=gym_id, user_id=trainer_user, version=version, changes=dict(TRAINER_DETAILS)
        )
        trainers.set_own_photo(session, gym_id=gym_id, user_id=trainer_user, data=sample_photo())
        rohan = members.find_member_by_mobile(session, gym_id, MEMBER[1])
        assert rohan is not None and rohan.user_id is not None
        engagement = trainers.propose(session, gym_id=gym_id, user_id=trainer_user, member_id=rohan.id)
        engagement_id, rohan_user = engagement.id, rohan.user_id
    with scoped_session(gym_id=gym_id, user_id=rohan_user) as session:
        trainers.accept(
            session, gym_id=gym_id, user_id=rohan_user, engagement_id=engagement_id, shares=["training", "measurements"]
        )
    weekday = today.weekday()
    items = [
        {"kind": "exercise", "exercise": "goblet-squat", "sets": 3, "reps": 12, "weight_g": 12000, "weekday": weekday},
        {"kind": "exercise", "exercise": "plank", "sets": 3, "seconds": 40, "weekday": (weekday + 1) % 7},
        {"kind": "task", "title": "20-minute walk", "due_on": today + timedelta(days=2), "note": "Easy pace"},
    ]
    with scoped_session(gym_id=gym_id, user_id=trainer_user) as session:
        trainers.assign(session, gym_id=gym_id, user_id=trainer_user, engagement_id=engagement_id, items=items)
    log.info("trainer %s trains %s", GYM_TRAINER[0], MEMBER[0])


def main() -> None:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    if settings.is_production:
        raise SystemExit("Refusing to seed a production database.")
    ensure_user(*PLATFORM_ADMIN, platform_admin=True)
    gym_id = ensure_gym("ironhouse-pune", "Iron House Gym", "Pune", OWNER)
    owner_id = ensure_user(*OWNER)
    ensure_setup(gym_id, owner_id)
    ensure_members(gym_id, owner_id)
    desk_id = ensure_user(*FRONT_DESK)
    ensure_role(gym_id, desk_id, "front_desk", FRONT_DESK[0], FRONT_DESK[1])
    ensure_visits(gym_id, desk_id)
    # Left with its setup checklist unfinished, to show a new gym.
    ensure_default_plans(ensure_gym("strong-nashik", "Strong Gym", "Nashik", SECOND_OWNER))
    ensure_library()
    ensure_trainer(gym_id, owner_id)
    # A personal account with no gym, to show training on its own (B4).
    ensure_user(*PERSONAL_USER)
    log.info("seed complete")


if __name__ == "__main__":
    main()
