"""Every module's router, in one list so main.py and the isolation test see the same set."""

from fastapi import APIRouter

from app.modules.dev.router import router as dev_router
from app.modules.gyms.router import router as gyms_router
from app.modules.identity.router import router as identity_router

ROUTERS: list[APIRouter] = [identity_router, gyms_router, dev_router]
