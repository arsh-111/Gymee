"""GYM-1 to GYM-6, AUTH-5. Acceptance: a second gym is registered with one command."""

from datetime import timedelta

import pytest
from sqlalchemy import text

from app import admin
from app.core.clock import clock
from app.core.db import scoped_session
from app.modules.gyms import service as gyms
from tests.factories import (
    client,
    latest_code,
    latest_link,
    make_gym,
    make_user,
    next_mobile,
    user_mobile,
)


def _register_via_api(admin_id, code: str, owner_mobile: str):
    return client(admin_id).post(
        "/api/v1/platform/gyms",
        json={
            "code": code,
            "name": "Second Gym",
            "city": "Nashik",
            "state": "Maharashtra",
            "owner_name": "Asha",
            "owner_mobile": owner_mobile,
        },
    )


def test_platform_admin_registers_a_second_gym_with_one_command(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_gym()
    owner_mobile = next_mobile()
    code = admin.main(
        [
            "create-gym",
            "--code",
            "strong-nashik",
            "--name",
            "Strong Gym",
            "--city",
            "Nashik",
            "--state",
            "Maharashtra",
            "--owner-name",
            "Asha",
            "--owner-mobile",
            owner_mobile,
        ]
    )
    assert code == 0
    assert "Created gym strong-nashik" in capsys.readouterr().out

    # The owner accepts from WhatsApp, sets a password and is signed in.
    token = latest_link(owner_mobile).rsplit("/", 1)[-1]
    c = client()
    view = c.get(f"/api/v1/invitations/{token}").json()
    assert view["gym_name"] == "Strong Gym" and view["state"] == "valid" and view["needs_password"]
    assert c.post(f"/api/v1/invitations/{token}/send-code").status_code == 202
    accepted = c.post(
        f"/api/v1/invitations/{token}/accept",
        json={"code": latest_code(owner_mobile), "password": "a-good-pass-1"},
    )
    assert accepted.status_code == 200
    me = c.get("/api/v1/me").json()
    assert [(g["code"], g["roles"]) for g in me["gyms"]] == [("strong-nashik", ["owner"])]


def test_repeating_a_registration_does_not_create_a_second_gym() -> None:
    admin_id = make_user(platform_admin=True)
    first = _register_via_api(admin_id, "repeat-gym", next_mobile())
    second = _register_via_api(admin_id, "repeat-gym", next_mobile())
    assert first.status_code == 201 and second.status_code == 200
    assert first.json()["gym_id"] == second.json()["gym_id"] and second.json()["is_new"] is False
    gyms_listed = client(admin_id).get("/api/v1/platform/gyms").json()
    assert [g["code"] for g in gyms_listed] == ["repeat-gym"]


def test_registration_creates_nothing_if_any_part_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken_invitation(*args: object, **kwargs: object) -> str:
        raise RuntimeError("invitation failed")

    monkeypatch.setattr(gyms, "create_invitation", broken_invitation)
    with pytest.raises(RuntimeError), scoped_session(scope="platform") as session:
        gyms.register_gym(
            session,
            code="half-gym",
            name="Half",
            city="Pune",
            state="MH",
            owner_name="X",
            owner_mobile=next_mobile(),
            actor_user_id=None,
        )
    with scoped_session(scope="platform") as session:
        assert session.execute(text("SELECT gym_id_for_code('half-gym')")).scalar_one() is None


def test_an_invitation_works_once() -> None:
    owner_mobile = next_mobile()
    admin_id = make_user(platform_admin=True)
    _register_via_api(admin_id, "once-gym", owner_mobile)
    token = latest_link(owner_mobile).rsplit("/", 1)[-1]
    c = client()
    c.post(f"/api/v1/invitations/{token}/send-code")
    c.post(
        f"/api/v1/invitations/{token}/accept",
        json={"code": latest_code(owner_mobile), "password": "pass-word-1"},
    )
    again = client().post(f"/api/v1/invitations/{token}/accept", json={"code": "123456", "password": "x-pass-word"})
    assert again.status_code == 410 and again.json()["code"] == "invitation_used"


def test_an_invitation_expires_after_72_hours_and_can_be_sent_again() -> None:
    owner_mobile = next_mobile()
    admin_id = make_user(platform_admin=True)
    gym_id = _register_via_api(admin_id, "late-gym", owner_mobile).json()["gym_id"]
    token = latest_link(owner_mobile).rsplit("/", 1)[-1]
    clock.freeze(clock.now() + timedelta(hours=72, minutes=1))
    assert client().get(f"/api/v1/invitations/{token}").json()["state"] == "expired"
    clock.unfreeze()

    resent = client(admin_id).post(f"/api/v1/platform/gyms/{gym_id}/resend-invitation")
    new_token = resent.json()["invitation_link"].rsplit("/", 1)[-1]
    assert client().get(f"/api/v1/invitations/{new_token}").json()["state"] == "valid"


def test_suspended_gym_keeps_data_but_blocks_its_screens() -> None:
    world = make_gym()
    admin_id = make_user(platform_admin=True)
    owner = client(world.owner_id)
    assert owner.get("/api/v1/gym/staff").status_code == 200
    assert (
        client(admin_id)
        .post(f"/api/v1/platform/gyms/{world.gym_id}/suspend", json={"reason": "unpaid"})
        .json()["status"]
        == "suspended"
    )
    blocked = owner.get("/api/v1/gym/staff")
    assert blocked.status_code == 403 and blocked.json()["code"] == "gym_suspended"
    client(admin_id).post(f"/api/v1/platform/gyms/{world.gym_id}/reactivate")
    assert owner.get("/api/v1/gym/staff").status_code == 200


def test_owner_signs_a_staff_member_out_of_every_device() -> None:
    world = make_gym()
    desk = client(world.front_desk_id)
    assert desk.get("/api/v1/me").status_code == 200
    staff = client(world.owner_id).get("/api/v1/gym/staff").json()["staff"]
    desk_role = next(s for s in staff if s["role"] == "front_desk")
    assert client(world.owner_id).post(f"/api/v1/gym/staff/{desk_role['role_id']}/sign-out").status_code == 200
    assert desk.get("/api/v1/me").status_code == 401


def test_removed_staff_lose_access_at_once() -> None:
    world = make_gym()
    desk_role = next(
        s for s in client(world.owner_id).get("/api/v1/gym/staff").json()["staff"] if s["role"] == "front_desk"
    )
    client(world.owner_id).post(f"/api/v1/gym/staff/{desk_role['role_id']}/remove")
    assert client(world.front_desk_id).get("/api/v1/me").json()["gyms"] == []


def test_owner_invites_front_desk_who_sets_a_password() -> None:
    world = make_gym()
    mobile = next_mobile()
    client(world.owner_id).post("/api/v1/gym/staff", json={"name": "Priya", "mobile": mobile})
    token = latest_link(mobile).rsplit("/", 1)[-1]
    c = client()
    c.post(f"/api/v1/invitations/{token}/send-code")
    c.post(
        f"/api/v1/invitations/{token}/accept",
        json={"code": latest_code(mobile), "password": "desk-pass-22"},
    )
    assert c.get("/api/v1/me").json()["gyms"][0]["roles"] == ["front_desk"]
    assert user_mobile(world.owner_id) != mobile
