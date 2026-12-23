"""Every module's router, in one list so main.py and the isolation test see the same set."""

from fastapi import APIRouter

ROUTERS: list[APIRouter] = []
