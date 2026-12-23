"""Platform commands (GYM-1). Runs the same service code as POST /api/v1/platform/gyms.

    python -m app.admin create-gym --code ironhouse-pune --name "Iron House Gym" \\
        --city Pune --state Maharashtra --owner-name "Owner Name" --owner-mobile +91XXXXXXXXXX
    python -m app.admin create-platform-admin --name "Admin" --mobile +91XXXXXXXXXX
    python -m app.admin resend-invitation --code ironhouse-pune
    python -m app.admin load-library
"""

import argparse
import sys

from sqlalchemy import text, update

from app.core.db import acting_as_user, scoped_session
from app.core.errors import AppError
from app.core.logging import configure_logging
from app.core.mobile import normalise_mobile
from app.core.settings import get_settings
from app.modules.gyms import service as gyms
from app.modules.identity import service as identity
from app.modules.identity.models import User
from app.modules.training import exercises


def create_gym(args: argparse.Namespace) -> None:
    with scoped_session(scope="platform") as session:
        result = gyms.register_gym(
            session,
            code=args.code,
            name=args.name,
            city=args.city,
            state=args.state,
            owner_name=args.owner_name,
            owner_mobile=args.owner_mobile,
            actor_user_id=None,
        )
    if result.is_new:
        print(f"Created gym {result.code} ({result.gym_id}).")
        print(f"Owner invitation sent. Link (works once, 72 hours): {result.invitation_link}")
    else:
        print(f"Gym {result.code} already exists ({result.gym_id}). Nothing was created.")


def create_platform_admin(args: argparse.Namespace) -> None:
    mobile = normalise_mobile(args.mobile)
    with scoped_session(scope="platform") as session:
        user_id = identity.find_user_id(session, mobile) or identity.create_user(session, mobile=mobile, name=args.name)
        with acting_as_user(session, user_id):
            session.execute(update(User).where(User.id == user_id).values(is_platform_admin=True))
    print(f"{args.name} is a platform administrator. They sign in with a one-time code.")


def grant_reviewer(args: argparse.Namespace) -> None:
    """EXL-8: mark a qualified trainer as able to approve exercises."""
    mobile = normalise_mobile(args.mobile)
    with scoped_session(scope="platform") as session:
        user_id = identity.find_user_id(session, mobile)
        if user_id is None:
            raise AppError("account_not_found", "No account uses this number.", 404)
        with acting_as_user(session, user_id):
            session.execute(update(User).where(User.id == user_id).values(is_exercise_reviewer=True))
    print("Done. They can now approve exercises.")


def load_library(args: argparse.Namespace) -> None:
    """B10: store the shipped library; new and changed exercises wait for a trainer."""
    with scoped_session(scope="platform") as session:
        counts = exercises.load_library(session)
    added, updated, drafted = counts["added"], counts["updated"], counts["drafted"]
    print(f"Library loaded: {added} added, {updated} updated, {drafted} corrections waiting for a trainer.")


def resend_invitation(args: argparse.Namespace) -> None:
    with scoped_session(scope="platform") as session:
        gym_id = session.execute(text("SELECT gym_id_for_code(:c)"), {"c": args.code}).scalar_one()
        if not gym_id:
            raise AppError("not_found", "No gym uses that code.", 404)
        link = gyms.resend_owner_invitation(session, gym_id, None)
    print(f"Invitation sent again. Link: {link}")


def main(argv: list[str]) -> int:
    configure_logging(get_settings().LOG_LEVEL)
    parser = argparse.ArgumentParser(prog="python -m app.admin")
    commands = parser.add_subparsers(dest="command", required=True)

    gym = commands.add_parser("create-gym", help="Register a gym and invite its owner")
    for flag in ("--code", "--name", "--city", "--state", "--owner-name", "--owner-mobile"):
        gym.add_argument(flag, required=True)
    gym.add_argument("--owner-email")
    gym.set_defaults(handler=create_gym)

    admin = commands.add_parser("create-platform-admin")
    admin.add_argument("--name", required=True)
    admin.add_argument("--mobile", required=True)
    admin.set_defaults(handler=create_platform_admin)

    reviewer = commands.add_parser("grant-exercise-reviewer")
    reviewer.add_argument("--mobile", required=True)
    reviewer.set_defaults(handler=grant_reviewer)

    library = commands.add_parser("load-library", help="Store the exercise library for review")
    library.set_defaults(handler=load_library)

    resend = commands.add_parser("resend-invitation")
    resend.add_argument("--code", required=True)
    resend.set_defaults(handler=resend_invitation)

    args = parser.parse_args(argv)
    try:
        args.handler(args)
    except AppError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
