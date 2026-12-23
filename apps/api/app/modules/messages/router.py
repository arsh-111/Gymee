import hashlib
import hmac
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse

from app.core.clock import clock
from app.core.context import DbSession, OwnerOnly
from app.core.errors import AppError
from app.core.settings import get_settings
from app.modules.members import service as members
from app.modules.messages import schemas
from app.modules.messages import service as messages

router = APIRouter(tags=["messages"])
PAGE = 50


@router.get("/messages", response_model=schemas.MessageList)
def list_messages(ctx: OwnerOnly, before: Annotated[datetime | None, Query()] = None) -> schemas.MessageList:
    """MSG-5: each message with sent, delivered or failed. Newest first, 50 a page."""
    rows = messages.list_messages(ctx.session, ctx.gym_id, limit=PAGE, before=before)
    names = members.member_names(ctx.session, ctx.gym_id, [r["member_id"] for r in rows if r["member_id"]])
    items = [schemas.MessageOut(member_name=names.get(r["member_id"]), **r) for r in rows]
    return schemas.MessageList(items=items, next_before=rows[-1]["created_at"] if len(rows) == PAGE else None)


def _secret() -> str:
    secret = get_settings().WHATSAPP_WEBHOOK_SECRET
    if not secret:
        # No secret configured means no webhook: never accept unsigned reports.
        raise AppError("forbidden", "Webhook not configured.", 403)
    return secret


@router.get("/webhooks/whatsapp", response_class=PlainTextResponse)
def verify_whatsapp_webhook(
    mode: Annotated[str, Query(alias="hub.mode")],
    token: Annotated[str, Query(alias="hub.verify_token")],
    challenge: Annotated[str, Query(alias="hub.challenge")],
) -> str:
    """Meta's one-time check when the webhook is registered."""
    if mode != "subscribe" or not hmac.compare_digest(token, _secret()):
        raise AppError("forbidden", "Wrong verify token.", 403)
    return challenge


@router.post("/webhooks/whatsapp", status_code=204)
async def whatsapp_delivery_reports(request: Request, session: DbSession) -> None:
    """MSG-5: delivery reports. Signed by Meta with the app secret over the raw body.
    Reports may repeat or arrive out of order; the status only moves forward (rule 4)."""
    body = await request.body()
    expected = "sha256=" + hmac.new(_secret().encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(request.headers.get("x-hub-signature-256", ""), expected):
        raise AppError("forbidden", "Bad signature.", 403)
    payload: dict[str, Any] = await request.json()
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for report in change.get("value", {}).get("statuses", []):
                errors = report.get("errors") or [{}]
                stamp = str(report.get("timestamp", ""))
                messages.record_delivery_report(
                    session,
                    str(report.get("id", "")),
                    str(report.get("status", "")),
                    errors[0].get("title"),
                    datetime.fromtimestamp(int(stamp), UTC) if stamp.isdigit() else clock.now(),
                )
