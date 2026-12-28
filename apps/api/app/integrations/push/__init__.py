"""Notifications on the phone app behind one interface (B3). Off unless PUSH_PROVIDER says otherwise."""

from functools import lru_cache

from app.core.settings import get_settings
from app.integrations.push.base import Notification, PushProvider


@lru_cache
def get_push() -> PushProvider | None:
    """The configured provider, or None when notifications are off."""
    settings = get_settings()
    if settings.PUSH_PROVIDER == "firebase":
        from app.integrations.push.firebase import FirebaseMessaging

        return FirebaseMessaging(settings.FIREBASE_SERVICE_ACCOUNT)
    if settings.PUSH_PROVIDER == "fake":
        from app.integrations.push.fake import FakePush

        return FakePush(settings.DEV_INBOX_PATH)
    return None


__all__ = ["Notification", "PushProvider", "get_push"]
