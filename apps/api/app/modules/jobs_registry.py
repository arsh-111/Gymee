"""Imports each module's jobs.py so its @job and @periodic handlers register."""

from app.modules.gyms import jobs as gyms_jobs  # noqa: F401
from app.modules.identity import jobs as identity_jobs  # noqa: F401
from app.modules.members import jobs as members_jobs  # noqa: F401
