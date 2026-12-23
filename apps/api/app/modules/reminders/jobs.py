from uuid import UUID

from sqlalchemy import text

from app.core.db import new_session
from app.core.jobs import periodic
from app.core.logging import get_logger
from app.modules.reminders import service as reminders

log = get_logger(__name__)


@periodic("reminders.send_due", every_seconds=900)
def send_due() -> None:
    """Every 15 minutes, so reminders start soon after sending hours open (MSG-4).
    Safe to repeat: each reminder is sent once. One gym failing does not stop the rest."""
    with new_session() as session:
        # platform_gyms() is SECURITY DEFINER: the worker may list gyms without a gym scope.
        gym_ids = [UUID(str(r)) for r in session.execute(text("SELECT id FROM platform_gyms()")).scalars()]
    for gym_id in gym_ids:
        try:
            reminders.send_due_reminders(gym_id)
        except Exception:
            log.exception("reminders failed for gym %s", gym_id)
