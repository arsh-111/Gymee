"""Member credentials and entrance device sync (B8, ATT-1 to ATT-14, MEM-8).

The device only adds scans; only the server changes members, payments and status. A
scan the server cannot count is stored with a flag for the owner, never thrown away.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError, conflict, not_found
from app.core.features import features_for
from app.core.ids import new_id
from app.core.settings import get_settings
from app.modules.attendance import codes
from app.modules.attendance.models import MemberCredential, Scan
from app.modules.attendance.service import Method, ScanIn, record_scan
from app.modules.gyms import service as gyms
from app.modules.members import service as members
from app.modules.members.events import MemberLeft, on_member_left

UploadResult = Literal["saved", "duplicate", "flagged"]
MAX_BATCH = 100
# A change is stamped before its transaction commits, so a sync could read past a change
# that commits a moment later. Each sync looks this far back again; resending is harmless.
SYNC_OVERLAP = timedelta(minutes=2)
PHOTO_LINK_SECONDS = 3600  # The device downloads photos right after the sync.


# --- Credentials -------------------------------------------------------------------


def _active(session: Session, member_id: UUID, kind: str) -> MemberCredential | None:
    return session.scalars(
        select(MemberCredential).where(
            MemberCredential.member_id == member_id,
            MemberCredential.kind == kind,
            MemberCredential.cancelled_at.is_(None),
        )
    ).first()


def _cancel_active(session: Session, member_id: UUID, kind: str) -> None:
    old = _active(session, member_id, kind)
    if old is not None:
        old.cancelled_at = clock.now()
        # Flush now: the database allows one active credential of a kind per member.
        session.flush()


@on_member_left
def _cancel_credentials_of_leaver(session: Session, event: MemberLeft) -> None:
    """USR-8, lifecycle "Inactive": someone who left can no longer use their QR code or card.
    The change reaches entrance devices with the next sync."""
    for kind in ("qr_key", "card", "rfid"):
        _cancel_active(session, event.member_id, kind)


def register_qr_key(session: Session, *, gym_id: UUID, user_id: UUID, public_key: str) -> MemberCredential:
    """B8: the member's phone made a key pair and sends the public half. A new key
    cancels the old one (new phone, cleared browser). The same key twice changes nothing.
    Raises not_found when the caller is not a member here, 422 invalid_public_key."""
    if not codes.is_valid_public_key(public_key):
        raise AppError("invalid_public_key", "This phone could not make a QR code.", 422, "public_key")
    member = members.find_member_for_user(session, gym_id, user_id)
    if member is None:
        raise not_found("member")
    members.lock_member(session, gym_id, member.id)  # Two phones registering at once.
    current = _active(session, member.id, "qr_key")
    if current is not None and current.public_key == public_key:
        return current
    _cancel_active(session, member.id, "qr_key")
    credential = MemberCredential(
        id=new_id(),
        gym_id=gym_id,
        member_id=member.id,
        kind="qr_key",
        public_key=public_key,
        created_by_name=member.name,
        created_at=clock.now(),
    )
    session.add(credential)
    session.flush()
    return credential


def own_qr_key(session: Session, *, gym_id: UUID, user_id: UUID) -> MemberCredential | None:
    member = members.find_member_for_user(session, gym_id, user_id)
    if member is None:
        raise not_found("member")
    return _active(session, member.id, "qr_key")


def issue_card(session: Session, *, gym_id: UUID, member_id: UUID, actor_name: str) -> str:
    """MEM-8: a new printed card. The old card stops working at once. Returns the card's
    code, shown once to print; only its hash is kept. Raises not_found, 409 member_removed."""
    member = members.lock_member(session, gym_id, member_id)
    if member.is_removed:
        raise conflict("member_removed", "This member was removed.")
    _cancel_active(session, member_id, "card")
    text = codes.new_card_code()
    session.add(
        MemberCredential(
            id=new_id(),
            gym_id=gym_id,
            member_id=member_id,
            kind="card",
            card_hash=codes.card_hash(codes.CardCode(text)),
            created_by_name=actor_name,
            created_at=clock.now(),
        )
    )
    session.flush()
    return text


def _require_rfid(gym_id: UUID) -> None:
    if not features_for(gym_id)["rfid"]:
        raise conflict("feature_off", "RFID cards are not available at this gym.")


def link_rfid_card(session: Session, *, gym_id: UUID, member_id: UUID, number: str, actor_name: str) -> dict[str, Any]:
    """ATT-7: staff tap a card on the reader to give it to a member; their old RFID card
    stops working at once. Only the hash is kept. Linking the same card again changes
    nothing. Raises not_found, 409 feature_off, member_removed or card_in_use, and 422
    invalid_rfid."""
    member = members.lock_member(session, gym_id, member_id)
    _require_rfid(gym_id)
    if member.is_removed:
        raise conflict("member_removed", "This member was removed.")
    if not codes.is_rfid(number):
        raise AppError("invalid_rfid", "Tap the card on the reader again.", 422, "number")
    card_hash = codes.card_hash(codes.rfid_code(number))
    holder = session.scalars(
        select(MemberCredential).where(
            MemberCredential.gym_id == gym_id,
            MemberCredential.card_hash == card_hash,
            MemberCredential.cancelled_at.is_(None),
        )
    ).first()
    if holder is not None and holder.member_id != member_id:
        raise conflict("card_in_use", "This card belongs to another member. Unlink it there first.")
    if holder is None:
        _cancel_active(session, member_id, "rfid")
        session.add(
            MemberCredential(
                id=new_id(),
                gym_id=gym_id,
                member_id=member_id,
                kind="rfid",
                card_hash=card_hash,
                created_by_name=actor_name,
                created_at=clock.now(),
            )
        )
        session.flush()
    return rfid_card(session, gym_id=gym_id, member_id=member_id)


def unlink_rfid_card(session: Session, *, gym_id: UUID, member_id: UUID) -> dict[str, Any]:
    """ATT-7: a lost card stops working at once (B8 "Credential: can be cancelled at once")."""
    members.lock_member(session, gym_id, member_id)
    _require_rfid(gym_id)
    _cancel_active(session, member_id, "rfid")
    return rfid_card(session, gym_id=gym_id, member_id=member_id)


def rfid_card(session: Session, *, gym_id: UUID, member_id: UUID) -> dict[str, Any]:
    """Whether the member has an RFID card, and when it was given; never its number."""
    members.get_member(session, gym_id, member_id)
    current = _active(session, member_id, "rfid")
    return {"is_linked": current is not None, "linked_at": current.created_at if current else None}


# --- Member list for devices (ATT-10) ------------------------------------------------


def _read_cursor(cursor: str) -> datetime:
    try:
        moment = datetime.fromisoformat(cursor)
    except ValueError as exc:
        raise AppError("invalid_cursor", "Start the member list again.", 422, "cursor") from exc
    if moment.tzinfo is None:
        raise AppError("invalid_cursor", "Start the member list again.", 422, "cursor")
    return moment


def sync_members(session: Session, gym_id: UUID, cursor: str | None) -> dict[str, Any]:
    """The whole list the first time (no cursor), then only changes. Removed members
    come back in `removed`, so the device deletes them. Cancelled credentials are simply
    missing from a member's entry, which the device replaces whole."""
    changed_after = _read_cursor(cursor) - SYNC_OVERLAP if cursor else None
    rows = members.device_members(session, gym_id, changed_after)
    ids = [r.id for r in rows if not r.is_removed]
    credentials: dict[UUID, list[MemberCredential]] = {}
    if ids:
        for c in session.scalars(
            select(MemberCredential).where(MemberCredential.member_id.in_(ids), MemberCredential.cancelled_at.is_(None))
        ):
            credentials.setdefault(c.member_id, []).append(c)
    # ATT-7: RFID cards are checked like printed cards, while the gym uses them.
    card_kinds = ("card", "rfid") if features_for(gym_id)["rfid"] else ("card",)
    entries = [
        {
            "id": r.id,
            "name": r.name,
            "photo_key": r.photo_key,
            "photo_url": members.photo_link_for_key(r.photo_key, PHOTO_LINK_SECONDS) if r.photo_key else None,
            "ends_on": r.ends_on,
            "status": r.status,
            "qr_keys": [
                {"credential_id": c.id, "public_key": c.public_key}
                for c in credentials.get(r.id, [])
                if c.kind == "qr_key"
            ],
            "card_hashes": [c.card_hash for c in credentials.get(r.id, []) if c.kind in card_kinds],
        }
        for r in rows
        if not r.is_removed
    ]
    newest = max((r.changed_at for r in rows), default=None)
    return {
        "members": entries,
        "removed": [r.id for r in rows if r.is_removed],
        "cursor": newest.isoformat() if newest else cursor,
        "is_full": cursor is None,
    }


# --- Scan upload (ATT-5, ATT-11) --------------------------------------------------


@dataclass(frozen=True)
class DeviceScan:
    scan_id: UUID
    scanned_at: datetime
    code: str


@dataclass(frozen=True)
class DeviceSender:
    device_id: UUID
    name: str


def _credential_for(session: Session, gym_id: UUID, code: codes.QrCode | codes.CardCode) -> MemberCredential | None:
    if isinstance(code, codes.QrCode):
        found = session.get(MemberCredential, code.credential_id)
        return found if found is not None and found.gym_id == gym_id and found.kind == "qr_key" else None
    # An RFID card given out again has older, cancelled rows: the active one wins.
    found = session.scalars(
        select(MemberCredential)
        .where(MemberCredential.gym_id == gym_id, MemberCredential.card_hash == codes.card_hash(code))
        .order_by(MemberCredential.cancelled_at.desc().nulls_first())
    ).first()
    # ATT-7: an RFID card is unknown while the gym has RFID switched off.
    if found is not None and found.kind == "rfid" and not features_for(gym_id)["rfid"]:
        return None
    return found


def _flag_for(
    session: Session, gym_id: UUID, scan: DeviceScan, credential: MemberCredential | None, now: datetime
) -> str | None:
    """Why this scan cannot count, or None if it can (B8 "Handling conflicts")."""
    settings = get_settings()
    if scan.scanned_at > now + timedelta(seconds=settings.DEVICE_CLOCK_WARN_SECONDS):
        return "clock_wrong"
    code = codes.parse_code(scan.code)
    if code is None:
        return "invalid_code"
    if credential is None:
        return "unknown_code"
    if isinstance(code, codes.QrCode):
        assert credential.public_key is not None
        if not codes.verify_signature(code, credential.public_key):
            return "invalid_code"
        if not codes.is_fresh(code.made_at, scan.scanned_at, max_age_seconds=settings.QR_CODE_MAX_AGE_SECONDS):
            return "code_expired"
    # A key replaced after the scan still counts: the member was at the gym with it.
    if credential.cancelled_at is not None and credential.cancelled_at <= scan.scanned_at:
        return "credential_cancelled"
    if members.get_member(session, gym_id, credential.member_id).is_removed:
        return "member_removed"
    return None


def _is_saved(session: Session, gym_id: UUID, client_key: str) -> bool:
    return (
        session.scalars(select(Scan.id).where(Scan.gym_id == gym_id, Scan.client_key == client_key)).first() is not None
    )


def _upload_one(
    session: Session, gym_id: UUID, sender: DeviceSender, scan: DeviceScan
) -> tuple[UploadResult, str | None]:
    client_key = f"device:{scan.scan_id}"
    if _is_saved(session, gym_id, client_key):
        return "duplicate", None
    parsed = codes.parse_code(scan.code)
    credential = _credential_for(session, gym_id, parsed) if parsed else None
    # Printed cards are QR codes too; an RFID tap is its own method (ATT-7).
    method: Method = "rfid" if credential is not None and credential.kind == "rfid" else "qr"
    flag = _flag_for(session, gym_id, scan, credential, clock.now())
    if flag is None:
        assert credential is not None
        record_scan(
            session,
            gym_id,
            ScanIn(
                member_id=credential.member_id,
                method=method,
                scanned_at=scan.scanned_at,
                client_key=client_key,
                recorded_by_name=sender.name,
                device_id=sender.device_id,
                credential_id=credential.id,
            ),
        )
        return "saved", None
    session.add(
        Scan(
            id=new_id(),
            gym_id=gym_id,
            member_id=credential.member_id if credential else None,
            method=method,
            scanned_at=scan.scanned_at,
            client_key=client_key,
            device_id=sender.device_id,
            recorded_by_name=sender.name,
            credential_id=credential.id if credential else None,
            flag=flag,
            created_at=clock.now(),
        )
    )
    session.flush()
    return "flagged", flag


def upload_scans(session: Session, gym_id: UUID, sender: DeviceSender, scans: list[DeviceScan]) -> list[dict[str, Any]]:
    """B8 "How scans upload safely": each scan ID is saved once, in the same transaction
    as its visit. Oldest first, so visits are built in scan-time order. Each scan gets its
    own answer; one that fails to save does not stop the others."""
    if len(scans) > MAX_BATCH:
        raise AppError("batch_too_large", f"Send at most {MAX_BATCH} scans at a time.", 422, "scans")
    answers: dict[UUID, dict[str, Any]] = {}
    for scan in sorted(scans, key=lambda s: s.scanned_at):
        try:
            with session.begin_nested():
                result, flag = _upload_one(session, gym_id, sender, scan)
        except IntegrityError:
            # The same scan, sent twice at once, was saved by the other request. Any other
            # broken rule is a real error and fails the batch, so the device retries.
            if not _is_saved(session, gym_id, f"device:{scan.scan_id}"):
                raise
            result, flag = "duplicate", None
        answers[scan.scan_id] = {"scan_id": scan.scan_id, "result": result, "flag": flag}
    return [answers[s.scan_id] for s in scans]


def flagged_scans(session: Session, gym_id: UUID, limit: int = 50) -> list[dict[str, Any]]:
    """Device scans that did not count, newest first, for the owner to look at."""
    rows = list(
        session.scalars(
            select(Scan)
            .where(Scan.gym_id == gym_id, Scan.flag.is_not(None))
            .order_by(Scan.created_at.desc())
            .limit(limit)
        )
    )
    names = members.member_names(session, gym_id, [r.member_id for r in rows if r.member_id])
    return [
        {
            "id": r.id,
            "scanned_at": r.scanned_at,
            "flag": r.flag,
            "member_id": r.member_id,
            "member_name": names.get(r.member_id) if r.member_id else None,
            "device_name": r.recorded_by_name,
        }
        for r in rows
    ]


def note_device_sync(
    session: Session, device_id: UUID, device_time: datetime | None, app_version: str | None, pending: int | None
) -> int:
    return gyms.record_device_sync(
        session, device_id=device_id, device_time=device_time, app_version=app_version, pending_scans=pending
    )
