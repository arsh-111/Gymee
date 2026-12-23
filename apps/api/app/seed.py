"""Sample gym, people and exercises for development (`make seed`). Never for production.

Safe to run again: everything is looked up before it is created. Sign-in codes appear
in the development inbox at http://localhost:3000/dev/inbox.
"""

from uuid import UUID

from sqlalchemy import update

from app.core.db import acting_as_user, scoped_session, set_scope
from app.core.logging import configure_logging, get_logger
from app.core.settings import get_settings
from app.modules.gyms import service as gyms
from app.modules.identity import service as identity
from app.modules.identity.models import User

log = get_logger("seed")

# Development sign-ins. Sample values only; README.md lists them.
PLATFORM_ADMIN = ("Platform Admin", "+919800000001")
OWNER = ("Vikram Rao", "+919800000002", "owner-pass-1")
FRONT_DESK = ("Priya Shah", "+919800000003", "desk-pass-1")
SECOND_OWNER = ("Asha Kulkarni", "+919800000010", "owner-pass-2")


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


def main() -> None:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    if settings.is_production:
        raise SystemExit("Refusing to seed a production database.")
    ensure_user(*PLATFORM_ADMIN, platform_admin=True)
    gym_id = ensure_gym("ironhouse-pune", "Iron House Gym", "Pune", OWNER)
    desk_id = ensure_user(*FRONT_DESK)
    ensure_role(gym_id, desk_id, "front_desk", FRONT_DESK[0], FRONT_DESK[1])
    ensure_gym("strong-nashik", "Strong Gym", "Nashik", SECOND_OWNER)
    log.info("seed complete")


if __name__ == "__main__":
    main()
