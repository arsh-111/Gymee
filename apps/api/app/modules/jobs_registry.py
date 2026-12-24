"""Imports each module's jobs.py so its @job and @periodic handlers register."""

from app.modules.attendance import jobs as attendance_jobs  # noqa: F401
from app.modules.billing import jobs as billing_jobs  # noqa: F401
from app.modules.gyms import jobs as gyms_jobs  # noqa: F401
from app.modules.identity import jobs as identity_jobs  # noqa: F401
from app.modules.members import jobs as members_jobs  # noqa: F401
from app.modules.messages import jobs as messages_jobs  # noqa: F401
from app.modules.reminders import jobs as reminders_jobs  # noqa: F401
from app.modules.trainers import jobs as trainers_jobs  # noqa: F401
