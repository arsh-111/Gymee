from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.core.context import DbSession, OwnerOnly, PlatformAdmin, Staff
from app.modules.gyms import schemas
from app.modules.gyms import service as gyms
from app.modules.identity import service as identity
from app.modules.identity.router import client_ip, set_session_cookies
from app.modules.plans import service as plans

router = APIRouter()


# --- Platform administrator (GYM-1, GYM-6) -------------------------------------


@router.post("/platform/gyms", response_model=schemas.GymRegistrationResult, tags=["platform"])
def register_gym(
    body: schemas.GymRegistrationRequest, admin: PlatformAdmin, response: Response
) -> schemas.GymRegistrationResult:
    result = gyms.register_gym(
        admin.session,
        code=body.code,
        name=body.name,
        city=body.city,
        state=body.state,
        owner_name=body.owner_name,
        owner_mobile=body.owner_mobile,
        actor_user_id=admin.user_id,
    )
    response.status_code = 201 if result.is_new else 200
    return schemas.GymRegistrationResult(**result.__dict__)


@router.get("/platform/gyms", response_model=list[schemas.PlatformGym], tags=["platform"])
def list_gyms(admin: PlatformAdmin) -> list[schemas.PlatformGym]:
    return [schemas.PlatformGym(**g) for g in gyms.list_gyms_for_platform(admin.session)]


@router.post("/platform/gyms/{gym_id}/suspend", response_model=schemas.GymStatus, tags=["platform"])
def suspend_gym(gym_id: UUID, body: schemas.SuspendRequest, admin: PlatformAdmin) -> schemas.GymStatus:
    gym = gyms.suspend_gym(admin.session, gym_id, admin.user_id, body.reason)
    return schemas.GymStatus(gym_id=gym.id, status=gym.status)


@router.post("/platform/gyms/{gym_id}/reactivate", response_model=schemas.GymStatus, tags=["platform"])
def reactivate_gym(gym_id: UUID, admin: PlatformAdmin) -> schemas.GymStatus:
    gym = gyms.reactivate_gym(admin.session, gym_id, admin.user_id)
    return schemas.GymStatus(gym_id=gym.id, status=gym.status)


@router.post(
    "/platform/gyms/{gym_id}/resend-invitation",
    response_model=schemas.InvitationLink,
    tags=["platform"],
)
def resend_invitation(gym_id: UUID, admin: PlatformAdmin) -> schemas.InvitationLink:
    return schemas.InvitationLink(invitation_link=gyms.resend_owner_invitation(admin.session, gym_id, admin.user_id))


# --- Invitations (public: the token is the credential) --------------------------


@router.get("/invitations/{token}", response_model=schemas.InvitationView, tags=["invitations"])
def view_invitation(token: str, session: DbSession) -> schemas.InvitationView:
    return schemas.InvitationView(**gyms.describe_invitation(session, token))


@router.post(
    "/invitations/{token}/send-code",
    response_model=schemas.Done,
    status_code=202,
    tags=["invitations"],
)
def send_invitation_code(token: str, request: Request, session: DbSession) -> schemas.Done:
    gyms.send_invitation_code(session, token, client_ip(request))
    return schemas.Done()


@router.post("/invitations/{token}/accept", response_model=schemas.Done, tags=["invitations"])
def accept_invitation(
    token: str, body: schemas.InvitationAcceptRequest, response: Response, session: DbSession
) -> schemas.Done:
    user_id = gyms.accept_invitation(session, token, body.code, body.password)
    set_session_cookies(response, identity.start_session(session, user_id))
    return schemas.Done()


# --- Staff (owner only) ---------------------------------------------------------


@router.get("/gym/staff", response_model=schemas.StaffList, tags=["gym"])
def list_staff(ctx: OwnerOnly) -> schemas.StaffList:
    return schemas.StaffList.model_validate(gyms.list_staff(ctx.session, ctx.gym_id))


@router.post("/gym/staff", response_model=schemas.InvitationLink, status_code=201, tags=["gym"])
def invite_staff(body: schemas.StaffInviteRequest, ctx: OwnerOnly) -> schemas.InvitationLink:
    link = gyms.invite_staff(
        ctx.session,
        gym_id=ctx.gym_id,
        actor_user_id=ctx.user_id,
        name=body.name,
        raw_mobile=body.mobile,
    )
    return schemas.InvitationLink(invitation_link=link)


@router.post("/gym/staff/{role_id}/remove", response_model=schemas.Done, tags=["gym"])
def remove_staff(role_id: UUID, ctx: OwnerOnly) -> schemas.Done:
    gyms.remove_staff(ctx.session, gym_id=ctx.gym_id, actor_user_id=ctx.user_id, role_id=role_id)
    return schemas.Done()


@router.post("/gym/staff/{role_id}/sign-out", response_model=schemas.Done, tags=["gym"])
def sign_out_staff(role_id: UUID, ctx: OwnerOnly) -> schemas.Done:
    gyms.sign_out_staff(ctx.session, gym_id=ctx.gym_id, actor_user_id=ctx.user_id, role_id=role_id)
    return schemas.Done()


# --- Entrance devices (AUTH-6, ATT-13, ATT-14) -------------------------------------


@router.get("/gym/devices", response_model=list[schemas.DeviceOut], tags=["gym"])
def list_devices(ctx: OwnerOnly) -> list[schemas.DeviceOut]:
    return [schemas.DeviceOut.model_validate(d) for d in gyms.list_devices(ctx.session, ctx.gym_id)]


@router.post("/gym/devices", response_model=schemas.DeviceAdded, status_code=201, tags=["gym"])
def add_device(body: schemas.DeviceIn, ctx: OwnerOnly) -> schemas.DeviceAdded:
    device, token = gyms.add_device(ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, name=body.name)
    return schemas.DeviceAdded(device=schemas.DeviceOut.model_validate(gyms.describe_device(device)), token=token)


@router.post("/gym/devices/{device_id}/cancel", response_model=schemas.DeviceOut, tags=["gym"])
def cancel_device(device_id: UUID, ctx: OwnerOnly) -> schemas.DeviceOut:
    device = gyms.cancel_device(
        ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, actor_name=ctx.name, device_id=device_id
    )
    return schemas.DeviceOut.model_validate(gyms.describe_device(device))


# --- Settings (GYM-5, ATT-19) ----------------------------------------------------


@router.get("/gym/settings", response_model=schemas.GymSettings, tags=["gym"])
def read_settings(ctx: Staff) -> schemas.GymSettings:
    return schemas.GymSettings.model_validate(gyms.read_gym_settings(ctx.session, ctx.gym_id))


@router.put("/gym/settings", response_model=schemas.GymSettings, tags=["gym"])
def save_settings(body: schemas.GymSettingsIn, ctx: OwnerOnly) -> schemas.GymSettings:
    changes = body.model_dump(exclude={"version"}, exclude_none=True)
    # Clearing the GST number is a real change (PAY-5), so an empty string is kept.
    if body.gst_number == "":
        changes["gst_number"] = None
    saved = gyms.update_settings(
        ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, version=body.version, changes=changes
    )
    return schemas.GymSettings.model_validate(saved)


@router.put("/gym/location", response_model=schemas.GymSettings, tags=["gym"])
def save_location(body: schemas.LocationIn, ctx: OwnerOnly) -> schemas.GymSettings:
    saved = gyms.set_location(
        ctx.session,
        gym_id=ctx.gym_id,
        actor_id=ctx.user_id,
        latitude=body.latitude,
        longitude=body.longitude,
        radius_m=body.checkin_radius_m,
        is_on=body.is_location_checkin_on,
    )
    return schemas.GymSettings.model_validate(saved)


@router.get("/gym/setup-checklist", response_model=schemas.SetupChecklist, tags=["gym"])
def setup_checklist(ctx: OwnerOnly) -> schemas.SetupChecklist:
    has_plan = bool(plans.list_plans(ctx.session, ctx.gym_id, include_unpriced=False))
    return schemas.SetupChecklist.model_validate(gyms.setup_checklist(ctx.session, ctx.gym_id, has_plan))
