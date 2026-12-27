from app.core.db import new_session, scoped_session
from app.core.jobs import periodic
from app.core.logging import get_logger
from app.modules.attendance.watch import watch_devices
from app.modules.gyms import service as gyms

log = get_logger(__name__)


@periodic("attendance.watch_devices", every_seconds=600)
def watch_all_devices() -> None:
    """Every 10 minutes, so a device silent for 30 minutes is reported within 40. Safe to
    repeat: an alert is raised once a day. One gym failing does not stop the rest."""
    with new_session() as session:
        # GYM-6: a paused or removed gym gets no messages or alerts.
        gym_ids = gyms.gym_ids_in_service(session)
    for gym_id in gym_ids:
        try:
            with scoped_session(gym_id=gym_id) as session:
                watch_devices(session, gym_id)
        except Exception:
            log.exception("device watch failed for gym %s", gym_id)
