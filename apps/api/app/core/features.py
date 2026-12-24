"""Release 2 switches for one gym (B12)."""

from uuid import UUID

from app.core.settings import get_settings


def features_for(gym_id: UUID) -> dict[str, bool]:
    """What the gym can use. The gateway account belongs to one gym (PAYMENTS_GYM_ID), so
    online payments are offered only there; the fake gateway serves every gym."""
    settings = get_settings()
    has_gateway = settings.PAYMENTS_PROVIDER == "fake" or str(gym_id) == settings.PAYMENTS_GYM_ID
    return {
        "online_payments": settings.FEATURE_ONLINE_PAYMENTS and has_gateway,
        "autopay": settings.FEATURE_AUTOPAY and has_gateway,
        "sms_fallback": settings.FEATURE_SMS_FALLBACK,
        "trainer_fees": settings.FEATURE_TRAINER_FEES,
        "diet_plans": settings.FEATURE_DIET_PLANS,
        "rfid": settings.FEATURE_RFID,
    }
