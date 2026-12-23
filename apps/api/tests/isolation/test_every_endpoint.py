"""NFR-7 and B13: try every endpoint as a signed-out caller, as every wrong role, and as
a user of another gym. A new endpoint without an entry in ACCESS fails this test.

Resource endpoints also get a check with a real id from gym A while acting in gym B,
which must answer 404 (B5), in the module's own tests and in `cross_gym_resources`.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from uuid import uuid4

import pytest

from app.main import app
from tests.factories import add_member, add_role, client, finish_setup, make_gym, make_user

ALL_ROLES = ("owner", "front_desk", "trainer", "member")
PUBLIC = "public"
SIGNED_IN = "signed_in"
PLATFORM = "platform"
DEVICE = "device"
WEBHOOK = "webhook"
# EXL-8: qualified trainers who approve the library, and the platform administrator.
REVIEWER = "reviewer"
LIBRARY = "library_staff"
STAFF = ("owner", "front_desk")

Access = str | tuple[str, ...]

# Every endpoint and who may call it. Tuples are gym roles.
ACCESS: dict[tuple[str, str], Access] = {
    ("GET", "/api/v1/health"): PUBLIC,
    ("GET", "/api/v1/dev/inbox"): PUBLIC,
    ("POST", "/api/v1/auth/otp/request"): PUBLIC,
    ("POST", "/api/v1/auth/otp/verify"): PUBLIC,
    ("POST", "/api/v1/auth/login"): PUBLIC,
    ("POST", "/api/v1/auth/login/second-factor"): PUBLIC,
    ("POST", "/api/v1/auth/signup"): PUBLIC,
    ("POST", "/api/v1/auth/password/reset"): PUBLIC,
    ("POST", "/api/v1/auth/refresh"): PUBLIC,
    ("POST", "/api/v1/auth/logout"): SIGNED_IN,
    ("POST", "/api/v1/auth/logout-all"): SIGNED_IN,
    ("GET", "/api/v1/me"): SIGNED_IN,
    ("GET", "/api/v1/invitations/{token}"): PUBLIC,
    ("POST", "/api/v1/invitations/{token}/send-code"): PUBLIC,
    ("POST", "/api/v1/invitations/{token}/accept"): PUBLIC,
    ("POST", "/api/v1/platform/gyms"): PLATFORM,
    ("GET", "/api/v1/platform/gyms"): PLATFORM,
    ("POST", "/api/v1/platform/gyms/{gym_id}/suspend"): PLATFORM,
    ("POST", "/api/v1/platform/gyms/{gym_id}/reactivate"): PLATFORM,
    ("POST", "/api/v1/platform/gyms/{gym_id}/resend-invitation"): PLATFORM,
    ("GET", "/api/v1/gym/staff"): ("owner",),
    ("POST", "/api/v1/gym/staff"): ("owner",),
    ("POST", "/api/v1/gym/staff/{role_id}/remove"): ("owner",),
    ("POST", "/api/v1/gym/staff/{role_id}/sign-out"): ("owner",),
    ("GET", "/api/v1/gym/settings"): STAFF,
    ("PUT", "/api/v1/gym/settings"): ("owner",),
    ("PUT", "/api/v1/gym/location"): ("owner",),
    ("GET", "/api/v1/gym/setup-checklist"): ("owner",),
    ("GET", "/api/v1/plans"): ALL_ROLES,
    ("POST", "/api/v1/plans"): ("owner",),
    ("PUT", "/api/v1/plans/{plan_id}"): ("owner",),
    ("POST", "/api/v1/plans/{plan_id}/offer"): ("owner",),
    ("GET", "/api/v1/plans/{plan_id}/history"): ("owner",),
    ("GET", "/api/v1/members"): STAFF,
    ("POST", "/api/v1/members"): STAFF,
    ("POST", "/api/v1/members/import/check"): ("owner",),
    ("POST", "/api/v1/members/import"): ("owner",),
    ("GET", "/api/v1/members/{member_id}"): STAFF,
    ("PUT", "/api/v1/members/{member_id}"): STAFF,
    ("POST", "/api/v1/members/{member_id}/photo"): STAFF,
    ("POST", "/api/v1/members/{member_id}/remove"): ("owner",),
    ("POST", "/api/v1/members/{member_id}/restore"): ("owner",),
    ("POST", "/api/v1/members/{member_id}/mark-left"): STAFF,
    ("POST", "/api/v1/members/{member_id}/invitation"): STAFF,
    ("GET", "/api/v1/me/member-profile"): ("member",),
    ("PUT", "/api/v1/me/member-profile"): ("member",),
    ("POST", "/api/v1/members/{member_id}/freeze"): ("owner",),
    ("GET", "/api/v1/members/{member_id}/payments"): STAFF,
    ("GET", "/api/v1/members/{member_id}/payment-quote"): STAFF,
    ("POST", "/api/v1/payments"): STAFF,
    ("GET", "/api/v1/payments"): STAFF,
    ("GET", "/api/v1/payments/export"): ("owner",),
    ("GET", "/api/v1/payments/{payment_id}"): STAFF,
    ("POST", "/api/v1/payments/{payment_id}/void"): ("owner",),
    ("POST", "/api/v1/payments/{payment_id}/refund"): ("owner",),
    ("GET", "/api/v1/invoices/{invoice_id}/pdf"): STAFF,
    ("GET", "/api/v1/me/invoices/{invoice_id}/pdf"): ("member",),
    ("POST", "/api/v1/visits/location"): ("member",),
    ("POST", "/api/v1/visits/manual"): STAFF,
    ("POST", "/api/v1/visits/{visit_id}/undo"): ("member",),
    ("POST", "/api/v1/visits/{visit_id}/correct"): ("owner",),
    ("GET", "/api/v1/members/{member_id}/visits"): STAFF,
    ("GET", "/api/v1/me/visits"): ("member",),
    ("POST", "/api/v1/visits/{visit_id}/check-out"): ("member",),
    ("POST", "/api/v1/members/{member_id}/check-out"): STAFF,
    ("PUT", "/api/v1/me/consents/location"): SIGNED_IN,
    ("GET", "/api/v1/messages"): ("owner",),
    ("GET", "/api/v1/call-list"): STAFF,
    ("POST", "/api/v1/members/{member_id}/calls"): STAFF,
    ("PUT", "/api/v1/me/promotions"): ("member",),
    ("GET", "/api/v1/dashboard"): STAFF,
    ("GET", "/api/v1/dashboard/busy-times"): ("owner",),
    ("GET", "/api/v1/analytics"): ("owner",),
    ("GET", "/api/v1/me/fees"): ("member",),
    ("GET", "/api/v1/gym/devices"): ("owner",),
    ("POST", "/api/v1/gym/devices"): ("owner",),
    ("POST", "/api/v1/gym/devices/{device_id}/cancel"): ("owner",),
    ("GET", "/api/v1/me/qr-key"): ("member",),
    ("PUT", "/api/v1/me/qr-key"): ("member",),
    ("POST", "/api/v1/members/{member_id}/card"): STAFF,
    ("GET", "/api/v1/scans/flagged"): ("owner",),
    # AUTH-6: an entrance device's own token; the gym comes from the device record.
    ("GET", "/api/v1/sync/members"): DEVICE,
    ("POST", "/api/v1/sync/scans"): DEVICE,
    # Signed by Meta with the app secret; reports name provider ids, never a gym.
    ("GET", "/api/v1/webhooks/whatsapp"): WEBHOOK,
    ("POST", "/api/v1/webhooks/whatsapp"): WEBHOOK,
    # Signed link, checked by signature; a link names one gym's file and expires.
    ("GET", "/api/v1/files/{key}"): PUBLIC,
    # Joining (USR-3 to USR-8): a person without a gym uses these. Another person's
    # request or a gym they are not in is tested in tests/integration/test_joining.py.
    ("POST", "/api/v1/invitations/{token}/decline"): PUBLIC,
    ("POST", "/api/v1/gyms/lookup-code"): SIGNED_IN,
    ("POST", "/api/v1/join-requests"): SIGNED_IN,
    ("GET", "/api/v1/me/join-requests"): SIGNED_IN,
    ("POST", "/api/v1/me/join-requests/{request_id}/cancel"): SIGNED_IN,
    ("POST", "/api/v1/me/gyms/{gym_id}/leave"): SIGNED_IN,
    ("GET", "/api/v1/join-requests"): ("owner",),
    ("POST", "/api/v1/join-requests/{request_id}/approve"): ("owner",),
    ("POST", "/api/v1/join-requests/{request_id}/decline"): ("owner",),
    ("GET", "/api/v1/gym/code"): ("owner",),
    ("PUT", "/api/v1/gym/code"): ("owner",),
    ("POST", "/api/v1/gym/code/replace"): ("owner",),
    # The person's own training answers and data (USR-10, USR-15): personal, never a gym's.
    ("GET", "/api/v1/training/profile"): SIGNED_IN,
    ("PUT", "/api/v1/training/profile"): SIGNED_IN,
    ("PUT", "/api/v1/training/health-consent"): SIGNED_IN,
    ("POST", "/api/v1/me/training-data/delete"): SIGNED_IN,
    ("GET", "/api/v1/me/data"): SIGNED_IN,
    ("POST", "/api/v1/me/delete/send-code"): SIGNED_IN,
    ("POST", "/api/v1/me/delete"): SIGNED_IN,
    # Phase 9: the library is the same for everyone; schedules, logs and stats are personal
    # (B4), and their privacy between people is tested in tests/integration/test_training.py.
    ("GET", "/api/v1/exercises"): SIGNED_IN,
    ("GET", "/api/v1/exercises/{slug}"): SIGNED_IN,
    ("GET", "/api/v1/review/library"): LIBRARY,
    ("PUT", "/api/v1/platform/exercises/{slug}"): PLATFORM,
    ("POST", "/api/v1/review/exercises/{slug}/approve"): REVIEWER,
    ("POST", "/api/v1/review/templates/{slug}/approve"): REVIEWER,
    ("GET", "/api/v1/training/templates"): SIGNED_IN,
    ("GET", "/api/v1/training/schedule"): SIGNED_IN,
    ("PUT", "/api/v1/training/schedule"): SIGNED_IN,
    ("POST", "/api/v1/training/schedule/suggest"): SIGNED_IN,
    ("POST", "/api/v1/training/schedule/from-template"): SIGNED_IN,
    ("PUT", "/api/v1/training/logs/{log_id}"): SIGNED_IN,
    ("GET", "/api/v1/training/logs"): SIGNED_IN,
    ("GET", "/api/v1/training/stats"): SIGNED_IN,
    ("PUT", "/api/v1/training/measurements/{measured_on}"): SIGNED_IN,
    ("GET", "/api/v1/training/measurements"): SIGNED_IN,
}


def api_routes() -> set[tuple[str, str]]:
    # The API description lists every endpoint, including nested routers.
    paths = app.openapi()["paths"]
    return {(method.upper(), path) for path, methods in paths.items() for method in methods}


def fill(path: str) -> str:
    return re.sub(r"\{[^}]+\}", lambda _: str(uuid4()), path)


def call(c: object, method: str, path: str) -> int:
    from fastapi.testclient import TestClient

    assert isinstance(c, TestClient)
    kwargs: dict[str, object] = {} if method in ("GET", "DELETE") else {"json": {}}
    return c.request(method, fill(path), **kwargs).status_code  # type: ignore[arg-type]


def test_every_endpoint_has_an_access_rule() -> None:
    routes = api_routes()
    missing = sorted(routes - ACCESS.keys())
    stale = sorted(ACCESS.keys() - routes)
    assert not missing, f"Add these endpoints to ACCESS with an isolation rule: {missing}"
    assert not stale, f"Remove endpoints that no longer exist: {stale}"


@dataclass
class World:
    gym_a: object
    role_users_a: dict[str, object]
    outsider_all_roles: object
    gym_b_id: object


@pytest.fixture
def world() -> World:
    a = make_gym("gym-a", "Gym A")
    b = make_gym("gym-b", "Gym B")
    role_users = {"owner": a.owner_id, "front_desk": a.front_desk_id}
    for role in ("trainer", "member"):
        user = make_user(f"A {role}")
        add_role(a.gym_id, user, role)
        role_users[role] = user
    # Someone who holds every role, but only in gym B.
    outsider = b.owner_id
    for role in ("front_desk", "trainer", "member"):
        add_role(b.gym_id, outsider, role)
    return World(gym_a=a, role_users_a=role_users, outsider_all_roles=outsider, gym_b_id=b.gym_id)


GYM_ENDPOINTS = sorted(key for key, access in ACCESS.items() if isinstance(access, tuple))
STAFF_ONLY = (PLATFORM, REVIEWER, LIBRARY)
SIGNED_IN_ENDPOINTS = sorted(key for key, access in ACCESS.items() if access == SIGNED_IN or access in STAFF_ONLY)


@pytest.mark.parametrize(("method", "path"), GYM_ENDPOINTS + SIGNED_IN_ENDPOINTS)
def test_signed_out_callers_are_refused(method: str, path: str) -> None:
    assert call(client(), method, path) == 401


@pytest.mark.parametrize(("method", "path"), sorted(k for k, v in ACCESS.items() if v in STAFF_ONLY))
def test_gym_users_cannot_use_platform_endpoints(method: str, path: str, world: World) -> None:
    for role, user in world.role_users_a.items():
        assert call(client(user), method, path) == 403, role  # type: ignore[arg-type]


@pytest.mark.parametrize(("method", "path"), sorted(k for k, v in ACCESS.items() if v in (PLATFORM, REVIEWER)))
def test_administrators_and_reviewers_keep_to_their_own_endpoints(method: str, path: str) -> None:
    # A reviewer cannot change content and the administrator cannot approve it (EXL-8, EXL-9).
    is_platform = ACCESS[(method, path)] == PLATFORM
    other = make_user("Reviewer", reviewer=True) if is_platform else make_user("Admin", platform_admin=True)
    assert call(client(other), method, path) == 403


@pytest.mark.parametrize(("method", "path"), GYM_ENDPOINTS)
def test_wrong_roles_are_refused(method: str, path: str, world: World) -> None:
    allowed = ACCESS[(method, path)]
    for role in ALL_ROLES:
        if role in allowed:
            continue
        user = world.role_users_a[role]
        status = call(client(user, world.gym_a.gym_id), method, path)  # type: ignore[arg-type, attr-defined]
        assert status == 403, f"{role} got {status}"


@pytest.mark.parametrize(("method", "path"), GYM_ENDPOINTS)
def test_users_of_another_gym_cannot_reach_this_gym(method: str, path: str, world: World) -> None:
    outsider = client(world.outsider_all_roles, world.gym_a.gym_id)  # type: ignore[arg-type, attr-defined]
    assert call(outsider, method, path) == 404


@pytest.mark.parametrize(("method", "path"), sorted(k for k, v in ACCESS.items() if v == DEVICE))
def test_device_endpoints_refuse_people(method: str, path: str, world: World) -> None:
    # A signed-in person, of any role, is not a device. Gym separation for devices is
    # tested in tests/integration/test_entrance.py.
    assert call(client(), method, path) == 401
    for role, user in world.role_users_a.items():
        assert call(client(user, world.gym_a.gym_id), method, path) == 401, role  # type: ignore[arg-type, attr-defined]


# Real resources of gym A, opened while acting in gym B: always 404, never 403 (B5).
CrossGymCase = Callable[[World], tuple[str, str] | tuple[str, str, dict[str, object]]]
cross_gym_resources: list[CrossGymCase] = []


@pytest.mark.parametrize("case", cross_gym_resources)
def test_real_resources_of_another_gym_answer_not_found(case: CrossGymCase, world: World) -> None:
    method, path, *body = case(world)
    outsider = client(world.outsider_all_roles, world.gym_b_id)  # type: ignore[arg-type]
    if body:  # A valid request, so the answer comes from the gym check, not from validation.
        headers = {"Idempotency-Key": "cross-gym-key-1"}
        assert outsider.request(method, path, json=body[0], headers=headers).status_code == 404
    else:
        assert call(outsider, method, path) == 404


def _staff_role_of_gym_a(world: World) -> tuple[str, str]:
    staff = client(world.gym_a.owner_id).get("/api/v1/gym/staff").json()["staff"]  # type: ignore[attr-defined]
    desk = next(s for s in staff if s["role"] == "front_desk")
    return "POST", f"/api/v1/gym/staff/{desk['role_id']}/sign-out"


cross_gym_resources.append(_staff_role_of_gym_a)


def _member_of_gym_a(world: World) -> tuple[str, str]:
    finish_setup(world.gym_a)  # type: ignore[arg-type]
    member = add_member(world.gym_a)  # type: ignore[arg-type]
    return "GET", f"/api/v1/members/{member['id']}"


def _plan_of_gym_a(world: World) -> tuple[str, str]:
    plans = client(world.gym_a.owner_id).get("/api/v1/plans").json()  # type: ignore[attr-defined]
    return "GET", f"/api/v1/plans/{plans[0]['id']}/history"


cross_gym_resources.extend([_member_of_gym_a, _plan_of_gym_a])


def _call_note_on_member_of_gym_a(world: World) -> tuple[str, str, dict[str, object]]:
    finish_setup(world.gym_a)  # type: ignore[arg-type]
    member = add_member(world.gym_a)  # type: ignore[arg-type]
    return "POST", f"/api/v1/members/{member['id']}/calls", {"outcome": "no_answer"}


cross_gym_resources.append(_call_note_on_member_of_gym_a)


def _check_in_member_of_gym_a(world: World) -> tuple[str, str, dict[str, object]]:
    finish_setup(world.gym_a)  # type: ignore[arg-type]
    member = add_member(world.gym_a)  # type: ignore[arg-type]
    return "POST", "/api/v1/visits/manual", {"member_id": member["id"]}


def _visit_of_gym_a(world: World) -> tuple[str, str, dict[str, object]]:
    finish_setup(world.gym_a)  # type: ignore[arg-type]
    member = add_member(world.gym_a)  # type: ignore[arg-type]
    desk = client(world.gym_a.front_desk_id)  # type: ignore[attr-defined]
    visit = desk.post(
        "/api/v1/visits/manual", json={"member_id": member["id"]}, headers={"Idempotency-Key": "visit-of-gym-a"}
    ).json()["visit"]
    return "POST", f"/api/v1/visits/{visit['id']}/correct", {"action": "remove", "reason": "test"}


def _visits_of_member_of_gym_a(world: World) -> tuple[str, str]:
    finish_setup(world.gym_a)  # type: ignore[arg-type]
    member = add_member(world.gym_a)  # type: ignore[arg-type]
    return "GET", f"/api/v1/members/{member['id']}/visits"


def _check_out_of_visit_of_gym_a(world: World) -> tuple[str, str]:
    _, path, _ = _visit_of_gym_a(world)
    return "POST", path.replace("/correct", "/check-out")


def _check_out_member_of_gym_a(world: World) -> tuple[str, str]:
    _, path = _visits_of_member_of_gym_a(world)
    return "POST", path.replace("/visits", "/check-out")


cross_gym_resources.extend(
    [
        _check_in_member_of_gym_a,
        _visit_of_gym_a,
        _visits_of_member_of_gym_a,
        _check_out_of_visit_of_gym_a,
        _check_out_member_of_gym_a,
    ]
)


def _device_of_gym_a(world: World) -> tuple[str, str]:
    owner = client(world.gym_a.owner_id)  # type: ignore[attr-defined]
    device = owner.post("/api/v1/gym/devices", json={"name": "Door"}).json()["device"]
    return "POST", f"/api/v1/gym/devices/{device['id']}/cancel"


def _card_for_member_of_gym_a(world: World) -> tuple[str, str]:
    finish_setup(world.gym_a)  # type: ignore[arg-type]
    member = add_member(world.gym_a)  # type: ignore[arg-type]
    return "POST", f"/api/v1/members/{member['id']}/card"


cross_gym_resources.extend([_device_of_gym_a, _card_for_member_of_gym_a])


def _join_request_of_gym_a(world: World, action: str) -> tuple[str, str, dict[str, object]]:
    finish_setup(world.gym_a)  # type: ignore[arg-type]
    code = client(world.gym_a.owner_id).get("/api/v1/gym/code").json()["code"]  # type: ignore[attr-defined]
    person = make_user("Wants In")
    request_id = client(person).post("/api/v1/join-requests", json={"code": code}).json()["request_id"]
    body: dict[str, object] = {"plan_id": str(uuid4()), "starts_on": "2026-12-24"} if action == "approve" else {}
    return "POST", f"/api/v1/join-requests/{request_id}/{action}", body


cross_gym_resources.append(lambda world: _join_request_of_gym_a(world, "approve"))
cross_gym_resources.append(lambda world: _join_request_of_gym_a(world, "decline"))
