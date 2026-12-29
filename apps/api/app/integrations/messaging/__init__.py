"""WhatsApp and SMS behind one interface (B3). The fake is the default outside production."""

from functools import lru_cache

from app.core.settings import get_settings
from app.integrations.messaging.base import MessagingProvider, OutgoingMessage, SendResult
from app.integrations.messaging.fake import FakeMessaging, add_to_dev_inbox, read_dev_inbox


@lru_cache
def get_whatsapp() -> MessagingProvider:
    settings = get_settings()
    if settings.MESSAGING_PROVIDER == "whatsapp":
        from app.integrations.messaging.whatsapp import WhatsAppCloud

        return WhatsAppCloud(settings.WHATSAPP_PHONE_NUMBER_ID, settings.WHATSAPP_ACCESS_TOKEN)
    return FakeMessaging(settings.DEV_INBOX_PATH, channel="whatsapp")


@lru_cache
def get_sms() -> MessagingProvider:
    settings = get_settings()
    if settings.SMS_PROVIDER == "msg91":
        from app.integrations.messaging.sms import Msg91Sms

        return Msg91Sms(settings.SMS_API_KEY, settings.SMS_SENDER_ID, settings.SMS_TEMPLATE_IDS)
    return FakeMessaging(settings.DEV_INBOX_PATH, channel="sms")


__all__ = [
    "MessagingProvider",
    "OutgoingMessage",
    "SendResult",
    "add_to_dev_inbox",
    "get_sms",
    "get_whatsapp",
    "read_dev_inbox",
]
