"""Drive the API at NFR-3 rates and judge response times against NFR-1.

Requests are started on a fixed schedule whether or not earlier ones have answered
(an open model), so a slow server cannot quietly lower the load it is given.
NFR-1: 95% of calls within 500 ms; a check-in within 1 second.
"""

import argparse
import asyncio
import json
import random
import time
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID

import httpx
from sqlalchemy import create_engine, text

from app.core.context import ACCESS_COOKIE
from app.core.db import scoped_session
from app.core.settings import get_settings
from app.modules.identity import service as identity
from loadtest.generate import LAST_NAMES, PLAN_FILE, card_code

CHECK_IN_LIMIT_MS = 1000
CALL_LIMIT_MS = 500


@dataclass(frozen=True)
class Gym:
    gym_id: str
    owner_access: str
    device_token: str
    member_ids: list[UUID]


def load_gyms() -> list[Gym]:
    plan = json.loads(PLAN_FILE.read_text())
    engine = create_engine(get_settings().DATABASE_MIGRATION_URL)
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT id, gym_id FROM members WHERE NOT is_removed")).all()
    engine.dispose()
    by_gym: dict[str, list[UUID]] = defaultdict(list)
    for member_id, gym_id in rows:
        by_gym[str(gym_id)].append(member_id)
    result = []
    for entry in plan:
        owner_id = UUID(entry["owner_id"])
        with scoped_session(user_id=owner_id) as session:
            access = identity.start_session(session, owner_id).access
        result.append(Gym(entry["gym_id"], access, entry["device_token"], by_gym[entry["gym_id"]]))
    return result


Timings = dict[str, list[tuple[float, bool]]]


async def timed(timings: Timings, name: str, send: Callable[[], Awaitable[httpx.Response]], ok: Callable) -> None:
    started = time.perf_counter()
    try:
        response = await send()
        passed = response.status_code == 200 and ok(response)
    except httpx.HTTPError:
        passed = False
    timings[name].append(((time.perf_counter() - started) * 1000, passed))


def check_in(client: httpx.AsyncClient, gyms: list[Gym], timings: Timings) -> Awaitable[None]:
    gym = random.choice(gyms)  # noqa: S311  # load mix, not security
    now = datetime.now(UTC).isoformat()
    body = {
        "device_time": now,
        "app_version": "load-test",
        "pending_scans": 0,
        "scans": [{"scan_id": str(uuid.uuid4()), "scanned_at": now, "code": card_code(random.choice(gym.member_ids))}],  # noqa: S311
    }
    headers = {"Authorization": f"Device {gym.device_token}"}
    return timed(
        timings,
        "check-in (device upload)",
        lambda: client.post("/api/v1/sync/scans", json=body, headers=headers),
        lambda r: r.json()["results"][0]["result"] in ("saved", "duplicate"),
    )


def read_paths(gym: Gym) -> dict[str, str]:
    first_of_month = date.today().replace(day=1).isoformat()
    surname = random.choice(LAST_NAMES.split())  # noqa: S311
    member = random.choice(gym.member_ids)  # noqa: S311
    return {
        "owner home": "/api/v1/dashboard",
        "busy times": "/api/v1/dashboard/busy-times",
        "member list": "/api/v1/members",
        "member search": f"/api/v1/members?q={surname}",
        "member page": f"/api/v1/members/{member}",
        "analytics": "/api/v1/analytics",
        "call list": "/api/v1/call-list",
        "payments this month": f"/api/v1/payments?from={first_of_month}",
    }


# Requests a second across all gyms: owners and desks reading, devices refreshing lists.
READ_RATES = {
    "owner home": 1.0,
    "busy times": 0.3,
    "member list": 1.0,
    "member search": 0.7,
    "member page": 1.0,
    "analytics": 0.3,
    "call list": 0.5,
    "payments this month": 0.5,
    "device member list": 0.3,
}


def read(client: httpx.AsyncClient, gyms: list[Gym], timings: Timings) -> Awaitable[None]:
    name = random.choices(list(READ_RATES), weights=list(READ_RATES.values()))[0]  # noqa: S311
    gym = random.choice(gyms)  # noqa: S311
    if name == "device member list":
        headers = {"Authorization": f"Device {gym.device_token}"}
        return timed(timings, name, lambda: client.get("/api/v1/sync/members", headers=headers), lambda r: True)
    headers = {"X-Gym-Id": gym.gym_id, "X-Requested-With": "gymee"}
    cookies = {ACCESS_COOKIE: gym.owner_access}
    path = read_paths(gym)[name]
    return timed(timings, name, lambda: client.get(path, headers=headers, cookies=cookies), lambda r: True)


async def at_rate(rate: float, seconds: float, start: Callable[[], Awaitable[None]]) -> None:
    began = time.perf_counter()
    tasks: list[asyncio.Task[None]] = []
    sent = 0
    while (elapsed := time.perf_counter() - began) < seconds:
        due = sent / rate
        if due > elapsed:
            await asyncio.sleep(due - elapsed)
        tasks.append(asyncio.ensure_future(start()))
        sent += 1
    await asyncio.gather(*tasks)


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def report(timings: Timings, seconds: float) -> bool:
    print(f"\n{'call':<26}{'count':>7}{'failed':>8}{'p50 ms':>9}{'p95 ms':>9}{'p99 ms':>9}{'max ms':>9}  limit")
    passed = True
    for name, results in sorted(timings.items()):
        times = [ms for ms, _ in results]
        failed = sum(1 for _, ok in results if not ok)
        limit = CHECK_IN_LIMIT_MS if name.startswith("check-in") else CALL_LIMIT_MS
        p95 = percentile(times, 0.95)
        verdict = "ok" if p95 <= limit and failed == 0 else "FAIL"
        passed = passed and verdict == "ok"
        print(
            f"{name:<26}{len(results):>7}{failed:>8}{percentile(times, 0.5):>9.0f}{p95:>9.0f}"
            f"{percentile(times, 0.99):>9.0f}{max(times):>9.0f}  p95 <= {limit} ms: {verdict}"
        )
    check_ins = len(timings.get("check-in (device upload)", []))
    print(f"\ncheck-ins: {check_ins / seconds:.1f} a second over {seconds:.0f} s")
    return passed


async def drive(base: str, seconds: float, warmup: float, check_ins: float) -> bool:
    gyms = load_gyms()
    print(f"{len(gyms)} gyms, {sum(len(g.member_ids) for g in gyms)} members")
    read_rate = sum(READ_RATES.values())
    limits = httpx.Limits(max_connections=200, max_keepalive_connections=100)
    async with httpx.AsyncClient(base_url=base, timeout=30, limits=limits) as client:
        for _ in range(100):
            try:
                if (await client.get("/api/v1/health")).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            await asyncio.sleep(0.5)
        discarded: Timings = defaultdict(list)
        await asyncio.gather(
            at_rate(check_ins / 2, warmup, lambda: check_in(client, gyms, discarded)),
            at_rate(read_rate / 2, warmup, lambda: read(client, gyms, discarded)),
        )
        timings: Timings = defaultdict(list)
        await asyncio.gather(
            at_rate(check_ins, seconds, lambda: check_in(client, gyms, timings)),
            at_rate(read_rate, seconds, lambda: read(client, gyms, timings)),
        )
    return report(timings, seconds)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8100")
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--warmup", type=float, default=10)
    parser.add_argument("--checkins", type=float, default=20)
    args = parser.parse_args()
    passed = asyncio.run(drive(args.base, args.seconds, args.warmup, args.checkins))
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
