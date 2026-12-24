"""Entrance codes, printed cards and device sync (B8, ATT-1 to ATT-14, MEM-8, AUTH-6)."""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Query

from app.core.clock import clock
from app.core.context import DeviceOnly, MemberOnly, OwnerOnly, Staff
from app.core.settings import get_settings
from app.modules.attendance import entrance, schemas

router = APIRouter(tags=["entrance"])


def _qr_key_out(credential_id: UUID | None) -> schemas.QrKeyOut:
    settings = get_settings()
    return schemas.QrKeyOut(
        credential_id=credential_id,
        server_time=clock.now(),
        refresh_seconds=settings.QR_CODE_REFRESH_SECONDS,
        max_age_seconds=settings.QR_CODE_MAX_AGE_SECONDS,
    )


@router.get("/me/qr-key", response_model=schemas.QrKeyOut)
def own_qr_key(ctx: MemberOnly) -> schemas.QrKeyOut:
    """The member's active QR key, so the phone knows whether its own key still works."""
    credential = entrance.own_qr_key(ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id)
    return _qr_key_out(credential.id if credential else None)


@router.put("/me/qr-key", response_model=schemas.QrKeyOut)
def register_qr_key(body: schemas.QrKeyIn, ctx: MemberOnly) -> schemas.QrKeyOut:
    """B8: the phone's public key. A new key cancels the old one."""
    credential = entrance.register_qr_key(
        ctx.session, gym_id=ctx.gym_id, user_id=ctx.user_id, public_key=body.public_key
    )
    return _qr_key_out(credential.id)


@router.post("/members/{member_id}/card", response_model=schemas.CardOut)
def issue_card(member_id: UUID, ctx: Staff) -> schemas.CardOut:
    """MEM-8: print or replace a member's card; the old one stops working at once."""
    return schemas.CardOut(
        code=entrance.issue_card(ctx.session, gym_id=ctx.gym_id, member_id=member_id, actor_name=ctx.name)
    )


@router.get("/members/{member_id}/rfid-card", response_model=schemas.RfidCardOut)
def rfid_card(member_id: UUID, ctx: Staff) -> dict[str, Any]:
    return entrance.rfid_card(ctx.session, gym_id=ctx.gym_id, member_id=member_id)


@router.put("/members/{member_id}/rfid-card", response_model=schemas.RfidCardOut)
def link_rfid_card(member_id: UUID, body: schemas.RfidIn, ctx: Staff) -> dict[str, Any]:
    """ATT-7: give a member an RFID card by tapping it on the reader."""
    return entrance.link_rfid_card(
        ctx.session, gym_id=ctx.gym_id, member_id=member_id, number=body.number, actor_name=ctx.name
    )


@router.post("/members/{member_id}/rfid-card/cancel", response_model=schemas.RfidCardOut)
def unlink_rfid_card(member_id: UUID, ctx: Staff) -> dict[str, Any]:
    """ATT-7: a lost RFID card stops working at once."""
    return entrance.unlink_rfid_card(ctx.session, gym_id=ctx.gym_id, member_id=member_id)


@router.get("/scans/flagged", response_model=list[schemas.FlaggedScanOut])
def flagged_scans(ctx: OwnerOnly) -> list[schemas.FlaggedScanOut]:
    return [schemas.FlaggedScanOut(**row) for row in entrance.flagged_scans(ctx.session, ctx.gym_id)]


@router.get("/sync/members", response_model=schemas.SyncMembersOut)
def sync_members(
    ctx: DeviceOnly,
    cursor: Annotated[str | None, Query(max_length=64)] = None,
    device_time: datetime | None = None,
    app_version: Annotated[str | None, Query(max_length=40)] = None,
    pending_scans: Annotated[int | None, Query(ge=0)] = None,
) -> schemas.SyncMembersOut:
    """ATT-10: the whole list first, then changes only."""
    offset = entrance.note_device_sync(ctx.session, ctx.device_id, device_time, app_version, pending_scans)
    listing = entrance.sync_members(ctx.session, ctx.gym_id, cursor)
    return schemas.SyncMembersOut(
        **listing,
        server_time=clock.now(),
        clock_offset_ms=offset,
        code_max_age_seconds=get_settings().QR_CODE_MAX_AGE_SECONDS,
    )


@router.post("/sync/scans", response_model=schemas.SyncScansOut)
def sync_scans(body: schemas.SyncScansIn, ctx: DeviceOnly) -> schemas.SyncScansOut:
    """ATT-5, ATT-11: each scan carries its own ID, so sending it again changes nothing."""
    offset = entrance.note_device_sync(
        ctx.session, ctx.device_id, body.device_time, body.app_version, body.pending_scans
    )
    results = entrance.upload_scans(
        ctx.session,
        ctx.gym_id,
        entrance.DeviceSender(device_id=ctx.device_id, name=ctx.name),
        [entrance.DeviceScan(scan_id=s.scan_id, scanned_at=s.scanned_at, code=s.code) for s in body.scans],
    )
    return schemas.SyncScansOut(
        results=[schemas.ScanAnswer(**r) for r in results], server_time=clock.now(), clock_offset_ms=offset
    )
