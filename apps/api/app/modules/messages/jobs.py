from app.core.db import new_session
from app.core.jobs import periodic
from app.core.logging import get_logger
from app.core.settings import get_settings
from app.modules.gyms import service as gyms
from app.modules.messages import service as messages

log = get_logger(__name__)


@periodic("messages.send_sms_fallbacks", every_seconds=60)
def send_sms_fallbacks() -> None:
    """MSG-6, every minute while SMS fallback is on. One gym failing does not stop the rest."""
    if not get_settings().FEATURE_SMS_FALLBACK:
        return
    with new_session() as session:
        # GYM-6: a paused or removed gym gets no messages or alerts.
        gym_ids = gyms.gym_ids_in_service(session)
    for gym_id in gym_ids:
        try:
            messages.send_sms_fallbacks(gym_id)
        except Exception:
            log.exception("SMS fallback failed for gym %s", gym_id)
