from typing import Annotated

from fastapi import APIRouter, Query

from app.core.context import OwnerOnly, Staff
from app.modules.attendance import service as attendance
from app.modules.reports import schemas
from app.modules.reports import service as reports

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=schemas.Dashboard)
def dashboard(ctx: Staff, plan_months: Annotated[int | None, Query(ge=1, le=36)] = None) -> schemas.Dashboard:
    """DSH-1, DSH-2, DSH-5. Money other than today's collection is the owner's alone."""
    return schemas.Dashboard.model_validate(
        reports.dashboard(ctx.session, ctx.gym_id, is_owner=ctx.has("owner"), plan_months=plan_months)
    )


@router.get("/dashboard/busy-times", response_model=schemas.BusyTimes)
def busy_times(ctx: OwnerOnly) -> schemas.BusyTimes:
    """DSH-3: visits by weekday and hour."""
    return schemas.BusyTimes.model_validate(attendance.busy_times(ctx.session, ctx.gym_id))
