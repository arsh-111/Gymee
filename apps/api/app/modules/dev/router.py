"""Development inbox: every message the fake provider 'sent' (phase 1). Never in production."""

from typing import Any

from fastapi import APIRouter

from app.core.errors import not_found
from app.core.settings import get_settings
from app.integrations.messaging import read_dev_inbox

router = APIRouter(tags=["development"])


@router.get("/dev/inbox")
def dev_inbox() -> list[dict[str, Any]]:
    settings = get_settings()
    if settings.is_production or settings.MESSAGING_PROVIDER != "fake":
        raise not_found()
    return read_dev_inbox(settings.DEV_INBOX_PATH)
