"""The payment gateway behind one interface (B3). The fake is the default outside production."""

import secrets
from functools import lru_cache

from app.core.settings import get_settings
from app.integrations.payments.base import (
    CreatedLink,
    CreatedMandate,
    Customer,
    DebitRequest,
    GatewayError,
    GatewayPayment,
    LinkRequest,
    LinkState,
    MandateRequest,
    PaymentGateway,
)
from app.integrations.payments.fake import FakeGateway

# The fake signs its webhooks with this when no secret is set. Random per process: the
# fake's webhooks are signed and checked in the same API process, and nobody outside can
# sign one. Never used with the real gateway.
DEV_WEBHOOK_SECRET = secrets.token_hex(32)


def webhook_secret() -> str:
    """The secret webhooks must be signed with, or "" when none is configured."""
    settings = get_settings()
    if settings.RAZORPAY_WEBHOOK_SECRET:
        return settings.RAZORPAY_WEBHOOK_SECRET
    return DEV_WEBHOOK_SECRET if settings.PAYMENTS_PROVIDER == "fake" else ""


@lru_cache
def get_gateway() -> PaymentGateway:
    settings = get_settings()
    if settings.PAYMENTS_PROVIDER == "razorpay":
        from app.integrations.payments.razorpay import RazorpayGateway

        return RazorpayGateway(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET, settings.PAYMENTS_GYM_ID)
    return FakeGateway(settings.DEV_GATEWAY_PATH, settings.APP_BASE_URL, webhook_secret())


def get_fake_gateway() -> FakeGateway | None:
    """The fake, for the development checkout page; None with a real gateway."""
    gateway = get_gateway()
    return gateway if isinstance(gateway, FakeGateway) else None


__all__ = [
    "CreatedLink",
    "CreatedMandate",
    "Customer",
    "DebitRequest",
    "GatewayError",
    "GatewayPayment",
    "LinkRequest",
    "LinkState",
    "MandateRequest",
    "PaymentGateway",
    "get_fake_gateway",
    "get_gateway",
    "webhook_secret",
]
