"""Every module's router, in one list so main.py and the isolation test see the same set."""

from fastapi import APIRouter

from app.modules.attendance.entrance_router import router as entrance_router
from app.modules.attendance.router import router as attendance_router
from app.modules.billing.router import router as billing_router
from app.modules.dev.router import router as dev_router
from app.modules.files.router import router as files_router
from app.modules.gyms.router import router as gyms_router
from app.modules.identity.router import router as identity_router
from app.modules.members.joining_router import router as joining_router
from app.modules.members.router import router as members_router
from app.modules.messages.router import router as messages_router
from app.modules.plans.router import router as plans_router
from app.modules.reminders.router import router as reminders_router
from app.modules.reports.router import router as reports_router
from app.modules.trainers.router import router as trainers_router
from app.modules.training.exercises_router import router as exercises_router
from app.modules.training.router import router as training_router

ROUTERS: list[APIRouter] = [
    identity_router,
    gyms_router,
    plans_router,
    members_router,
    joining_router,
    billing_router,
    attendance_router,
    entrance_router,
    messages_router,
    reminders_router,
    reports_router,
    training_router,
    trainers_router,
    exercises_router,
    files_router,
    dev_router,
]
