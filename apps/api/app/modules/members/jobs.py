from uuid import UUID

from sqlalchemy import text

from app.core.db import new_session, set_scope
from app.core.jobs import periodic
from app.modules.members import service as members


@periodic("members.refresh_statuses", every_seconds=3600)
def refresh_statuses() -> None:
    """Hourly, so a status turns over soon after midnight in each gym's own time zone.
    Safe to repeat: it only writes statuses that changed. One transaction per gym, so
    one gym's failure does not hold back the others."""
    with new_session() as session:
        # platform_gyms() is SECURITY DEFINER: the worker may list gyms without a gym scope.
        gym_ids = [UUID(str(r)) for r in session.execute(text("SELECT id FROM platform_gyms()")).scalars()]
    for gym_id in gym_ids:
        with new_session() as session, session.begin():
            set_scope(session, gym_id=gym_id)
            members.refresh_all_statuses(session, gym_id)
