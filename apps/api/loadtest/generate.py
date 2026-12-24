"""NFR-3 sample data: gyms of 500 members, most with a paid period, half with a previous
one, 30 days of visits, a printed card each and one entrance device per gym.

Gyms, owners and devices go through the services, so they are set up exactly as in
the app. Members and their history are bulk SQL as the owning role: 50,000 members
through the services would take most of an hour. Development only.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path
from uuid import UUID

from sqlalchemy import create_engine, text

from app.core.db import scoped_session
from app.core.settings import get_settings
from app.modules.gyms import service as gyms
from app.modules.members.jobs import refresh_statuses
from app.seed import ensure_gym, ensure_setup, ensure_user

PLAN_FILE = Path("/tmp/gymee-load.json")  # noqa: S108  # inside the throwaway container
OWNER_PASSWORD = "load-test-owner-password"  # noqa: S105  # sample data in a throwaway database


def card_code(member_id: UUID) -> str:
    """The printed card of a sample member. Matches the hash written by BULK_SQL."""
    return "C1." + hashlib.sha256(f"load-{member_id}".encode()).hexdigest()[:22]


def make_gym(index: int) -> dict[str, str]:
    owner = (f"Load Owner {index}", f"+9190{index:08d}", OWNER_PASSWORD)
    gym_id = ensure_gym(f"load-{index}", f"Load Gym {index}", "Pune", owner)
    owner_id = ensure_user(*owner)  # finds the account ensure_gym made
    ensure_setup(gym_id, owner_id)
    with scoped_session(gym_id=gym_id, user_id=owner_id) as session:
        _, token = gyms.add_device(session, gym_id=gym_id, actor_id=owner_id, name="Front door")
    return {"gym_id": str(gym_id), "owner_id": str(owner_id), "device_token": token}


FIRST_NAMES = (
    "Aarav Vivaan Aditya Rohan Arjun Ishaan Kabir Neha Priya Ananya Diya Kavya Meera Riya Sneha Pooja Rahul Amit Sanjay"
    " Vikram"
)
LAST_NAMES = (
    "Patil Joshi Kulkarni Deshmukh Shinde Pawar Jadhav More Kale Gaikwad Sharma Verma Iyer Nair Rao Mehta Shah Gupta"
    " Singh Khan"
)

BULK_SQL = """
CREATE TEMP TABLE load_gyms AS
SELECT g.id, v.plan_id, v.id AS version_id, coalesce(v.price_paise, 250000) AS price
FROM gyms g
JOIN LATERAL (
  SELECT pv.* FROM plan_versions pv WHERE pv.gym_id = g.id AND pv.length_months = 3
  ORDER BY pv.created_at DESC LIMIT 1
) v ON true
WHERE g.code LIKE 'load-%';

INSERT INTO members (id, gym_id, name, mobile, joined_on, profile_completed_at, status_cached, created_at)
SELECT gen_random_uuid(), g.id,
       (string_to_array(:first_names, ' '))[1 + n % 20] || ' '
         || (string_to_array(:last_names, ' '))[1 + (n / 20) % 20],
       '+917000' || lpad(n::text, 6, '0'),
       current_date - (n % 400),
       CASE WHEN n % 3 <> 0 THEN now() END,
       'pending_payment', now()
FROM load_gyms g CROSS JOIN generate_series(1, :members) AS n;

CREATE TEMP TABLE load_members AS
SELECT m.id, m.gym_id, right(m.mobile, 6)::int AS n FROM members m JOIN load_gyms g ON g.id = m.gym_id;

-- End dates from 40 days ago to 79 days ahead, so every status appears; every 25th
-- member has not paid yet and every 12th still owes part of the fee.
INSERT INTO memberships (id, gym_id, member_id, plan_id, plan_version_id, price_paise, starts_on, ends_on,
                         is_current, is_activated, activated_at, balance_paise, balance_due_on, source, created_at)
SELECT gen_random_uuid(), lm.gym_id, lm.id, g.plan_id, g.version_id, g.price,
       e.ends_on - 89, e.ends_on, true, true, now(),
       CASE WHEN lm.n % 12 = 0 THEN 50000 ELSE 0 END,
       CASE WHEN lm.n % 12 = 0 THEN e.ends_on - 75 END,
       CASE WHEN lm.n % 2 = 0 THEN 'renewal' ELSE 'new' END, now()
FROM load_members lm
JOIN load_gyms g ON g.id = lm.gym_id
CROSS JOIN LATERAL (SELECT current_date + ((lm.n * 37) % 120) - 40 AS ends_on) e
WHERE lm.n % 25 <> 0;

INSERT INTO memberships (id, gym_id, member_id, plan_id, plan_version_id, price_paise, starts_on, ends_on,
                         is_current, is_activated, activated_at, balance_paise, source, created_at)
SELECT gen_random_uuid(), c.gym_id, c.member_id, c.plan_id, c.plan_version_id, c.price_paise,
       c.starts_on - 90, c.starts_on - 1, false, true, now(), 0, 'new', now()
FROM memberships c JOIN load_members lm ON lm.id = c.member_id
WHERE c.is_current AND lm.n % 2 = 0;

INSERT INTO payments (id, gym_id, member_id, membership_id, amount_paise, method, paid_on,
                      idempotency_key, recorded_by_name, created_at)
SELECT gen_random_uuid(), ms.gym_id, ms.member_id, ms.id, ms.price_paise - ms.balance_paise,
       CASE WHEN lm.n % 3 = 0 THEN 'cash' ELSE 'upi' END,
       ms.starts_on, 'load:' || ms.id, 'Front desk', now()
FROM memberships ms JOIN load_members lm ON lm.id = ms.member_id;

-- About 11 visits a month each, Monday to Saturday, until a few days after the end date.
INSERT INTO visits (id, gym_id, member_id, started_at, visit_on, method, member_status,
                    recorded_by_name, ended_at, end_method, created_at)
SELECT gen_random_uuid(), p.gym_id, p.member_id, p.started_at, p.day, 'qr', 'active',
       'Front door', p.started_at + make_interval(mins => 40 + (p.h % 50)::int), 'scan', now()
FROM (
  SELECT lm.gym_id, lm.id AS member_id, d.day, h.h,
         (d.day + make_interval(hours => 6 + (h.h % 14)::int, mins => (h.h % 60)::int)) AT TIME ZONE 'Asia/Kolkata'
           AS started_at
  FROM load_members lm
  JOIN memberships ms ON ms.member_id = lm.id AND ms.is_current
  JOIN (
    SELECT day::date AS day FROM generate_series(current_date - 29, current_date - 1, interval '1 day') AS day
    WHERE extract(isodow FROM day) <> 7
  ) d ON d.day <= ms.ends_on + 3
  CROSS JOIN LATERAL (SELECT abs(hashtext(lm.id::text || d.day::text)::bigint) AS h) h
) p
WHERE p.h % 100 < 45;

UPDATE members m SET last_visit_on = v.last_on
FROM (SELECT member_id, max(visit_on) AS last_on FROM visits GROUP BY member_id) v
WHERE v.member_id = m.id AND m.gym_id IN (SELECT id FROM load_gyms);

INSERT INTO member_credentials (id, gym_id, member_id, kind, card_hash, created_by_name, created_at)
SELECT gen_random_uuid(), lm.gym_id, lm.id, 'card',
       encode(sha256(convert_to('C1.' || left(encode(sha256(convert_to('load-' || lm.id::text, 'UTF8')), 'hex'), 22),
                                'UTF8')), 'hex'),
       'Load test', now()
FROM load_members lm;
"""


def fill_members(members_per_gym: int) -> None:
    engine = create_engine(get_settings().DATABASE_MIGRATION_URL)
    with engine.begin() as connection:
        for statement in (s for s in BULK_SQL.split(";\n") if s.strip()):
            connection.execute(
                text(statement),
                {"members": members_per_gym, "first_names": FIRST_NAMES, "last_names": LAST_NAMES},
            )
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text("ANALYZE"))
    engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gyms", type=int, default=100)
    parser.add_argument("--members", type=int, default=500)
    args = parser.parse_args()
    started = time.perf_counter()
    plan = [make_gym(i) for i in range(1, args.gyms + 1)]
    print(f"{args.gyms} gyms with owners and devices in {time.perf_counter() - started:.0f} s")
    started = time.perf_counter()
    fill_members(args.members)
    print(
        f"{args.gyms * args.members} members with periods, payments, visits and cards in "
        f"{time.perf_counter() - started:.0f} s"
    )
    started = time.perf_counter()
    refresh_statuses()
    print(f"hourly status job over every gym: {time.perf_counter() - started:.1f} s")
    PLAN_FILE.write_text(json.dumps(plan))


if __name__ == "__main__":
    main()
