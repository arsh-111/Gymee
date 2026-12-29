from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Query, UploadFile

from app.core.context import GymContext, MemberOnly, OwnerOnly, Staff
from app.core.settings import get_settings
from app.modules.members import ledger_import, schemas
from app.modules.members import service as members

router = APIRouter(tags=["members"])

Upload = Annotated[UploadFile, File()]


def _detail(ctx: GymContext, member_id: UUID) -> schemas.MemberOut:
    return schemas.MemberOut.model_validate(members.member_detail(ctx.session, ctx.gym_id, member_id))


@router.get("/members", response_model=schemas.MemberPage)
def list_members(
    ctx: Staff,
    q: Annotated[str | None, Query(max_length=60)] = None,
    status: Annotated[str | None, Query(max_length=20)] = None,
    cursor: Annotated[str | None, Query(max_length=300)] = None,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
) -> schemas.MemberPage:
    page = members.list_members(ctx.session, ctx.gym_id, query=q, status=status, cursor=cursor, limit=limit)
    return schemas.MemberPage.model_validate(page)


@router.post("/members", response_model=schemas.MemberOut, status_code=201)
def add_member(body: schemas.MemberIn, ctx: Staff) -> schemas.MemberOut:
    member = members.add_member(
        ctx.session,
        gym_id=ctx.gym_id,
        actor_id=ctx.user_id,
        name=body.name,
        raw_mobile=body.mobile,
        plan_id=body.plan_id,
        starts_on=body.starts_on,
        date_of_birth=body.date_of_birth,
    )
    return _detail(ctx, member.id)


@router.post("/members/import/check", response_model=schemas.ImportCheck)
async def check_import(file: Upload, ctx: OwnerOnly) -> schemas.ImportCheck:
    rows = ledger_import.check_rows(ctx.session, ctx.gym_id, file.filename or "", await file.read())
    return schemas.ImportCheck.model_validate(ledger_import.summarise(rows))


@router.post("/members/import", response_model=schemas.ImportResult)
async def run_import(file: Upload, ctx: OwnerOnly) -> schemas.ImportResult:
    result = ledger_import.import_rows(
        ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, filename=file.filename or "", content=await file.read()
    )
    return schemas.ImportResult.model_validate(result)


@router.get("/members/{member_id}", response_model=schemas.MemberOut)
def read_member(member_id: UUID, ctx: Staff) -> schemas.MemberOut:
    return _detail(ctx, member_id)


@router.put("/members/{member_id}", response_model=schemas.MemberOut)
def edit_member(member_id: UUID, body: schemas.MemberEdit, ctx: Staff) -> schemas.MemberOut:
    changes = body.model_dump(exclude={"version"}, exclude_unset=True)
    members.update_member(
        ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, member_id=member_id, version=body.version, changes=changes
    )
    return _detail(ctx, member_id)


@router.post("/members/{member_id}/photo", response_model=schemas.MemberOut)
async def upload_photo(member_id: UUID, photo: Upload, ctx: Staff) -> schemas.MemberOut:
    members.set_photo(
        ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, member_id=member_id, data=await photo.read()
    )
    return _detail(ctx, member_id)


@router.post("/members/{member_id}/remove", response_model=schemas.MemberOut)
def remove_member(member_id: UUID, body: schemas.ReasonIn, ctx: OwnerOnly) -> schemas.MemberOut:
    members.remove_member(ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, member_id=member_id, reason=body.reason)
    return _detail(ctx, member_id)


@router.post("/members/{member_id}/restore", response_model=schemas.MemberOut)
def restore_member(member_id: UUID, ctx: OwnerOnly) -> schemas.MemberOut:
    members.restore_member(ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, member_id=member_id)
    return _detail(ctx, member_id)


@router.post("/members/{member_id}/mark-left", response_model=schemas.MemberOut)
def mark_left(member_id: UUID, ctx: Staff) -> schemas.MemberOut:
    members.mark_left(ctx.session, gym_id=ctx.gym_id, actor_id=ctx.user_id, member_id=member_id)
    return _detail(ctx, member_id)


@router.post("/members/{member_id}/freeze", response_model=schemas.MemberOut)
def freeze_membership(member_id: UUID, body: schemas.FreezeIn, ctx: OwnerOnly) -> schemas.MemberOut:
    """MEM-7: the owner freezes the current period; the end date moves by the days."""
    members.freeze_membership(
        ctx.session,
        gym_id=ctx.gym_id,
        actor_id=ctx.user_id,
        member_id=member_id,
        starts_on=body.starts_on,
        days=body.days,
        reason=body.reason,
        max_days=get_settings().FREEZE_MAX_DAYS,
    )
    return _detail(ctx, member_id)


@router.post("/members/{member_id}/invitation", response_model=schemas.InvitationSent)
def resend_invitation(member_id: UUID, ctx: Staff) -> schemas.InvitationSent:
    """MEM-9: send the profile link again, for members added or imported without one."""
    member = members.get_member(ctx.session, ctx.gym_id, member_id)
    if member.user_id is not None or member.is_removed:
        return schemas.InvitationSent(is_sent=False)
    members.send_member_invitation(ctx.session, gym_id=ctx.gym_id, member=member, actor_id=ctx.user_id)
    return schemas.InvitationSent(is_sent=True)


@router.get("/me/member-profile", response_model=schemas.OwnProfile)
def read_own_profile(ctx: MemberOnly) -> schemas.OwnProfile:
    return schemas.OwnProfile.model_validate(members.own_profile(ctx.session, ctx.gym_id, ctx.user_id))


@router.put("/me/member-profile", response_model=schemas.ProfileSaved)
def complete_profile(body: schemas.OwnProfileIn, ctx: MemberOnly) -> schemas.ProfileSaved:
    values = body.model_dump(exclude={"accepted_notice", "allow_promotions", "parent_mobile"})
    saved = members.complete_own_profile(
        ctx.session,
        gym_id=ctx.gym_id,
        user_id=ctx.user_id,
        values=values,
        accepted_notice=body.accepted_notice,
        allow_promotions=body.allow_promotions,
        raw_parent_mobile=body.parent_mobile,
    )
    return schemas.ProfileSaved(is_sent=saved is not None, is_waiting_for_parent=saved is None)
