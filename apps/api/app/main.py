"""Creates the API and joins each module's router under /api/v1."""

import time
from collections.abc import Awaitable, Callable

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.db import get_engine
from app.core.errors import install_error_handlers
from app.core.ids import new_id
from app.core.logging import configure_logging, get_logger, request_id_var
from app.core.monitoring import start_error_tracking
from app.core.settings import get_settings
from app.modules.registry import ROUTERS

log = get_logger("api.request")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    start_error_tracking("api")
    app = FastAPI(
        title=f"{settings.APP_NAME} API",
        version="1.0.0",
        # The web client is generated from the code (make client), so production does not
        # hand every route to whoever asks; no schema also means no docs pages.
        openapi_url=None if settings.is_production else "/api/v1/openapi.json",
    )
    install_error_handlers(app)

    @app.middleware("http")
    async def require_same_site_header(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # B11: a change sent with cookies must carry a header that a cross-site form or
        # image cannot set. Calls authenticated by header (devices, webhooks) are exempt.
        is_change = request.method not in ("GET", "HEAD", "OPTIONS")
        uses_cookies = "authorization" not in request.headers
        is_webhook = request.url.path.startswith("/api/v1/webhooks/")
        if is_change and uses_cookies and not is_webhook and request.headers.get("x-requested-with") != "gymee":
            return JSONResponse(
                {
                    "code": "forbidden",
                    "message": "Missing request header.",
                    "field": None,
                    "request_id": None,
                },
                status_code=403,
            )
        return await call_next(request)

    @app.middleware("http")
    async def request_context(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        request_id = request.headers.get("x-request-id") or str(new_id())
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["x-request-id"] = request_id
        # B11: answers hold personal data, so no cache keeps one unless the route says so
        # (signed photo links do), and browsers never second-guess the declared file type.
        response.headers.setdefault("cache-control", "no-store")
        response.headers["x-content-type-options"] = "nosniff"
        # Path and status only: query strings and bodies can hold personal data (ATT-20).
        log.info(
            "%s %s %s %.0fms",
            request.method,
            request.url.path,
            response.status_code,
            (time.perf_counter() - started) * 1000,
        )
        return response

    api = APIRouter(prefix="/api/v1")

    @api.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        with get_engine().connect() as conn:
            conn.execute(text("select 1"))
        return {"status": "ok"}

    for router in ROUTERS:
        api.include_router(router)
    app.include_router(api)
    return app


app = create_app()
