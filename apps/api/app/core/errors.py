"""The one error shape every endpoint returns (B5)."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger, request_id_var

log = get_logger(__name__)


class AppError(Exception):
    """A failure the screen can explain. `code` is translated on the screen."""

    def __init__(
        self,
        code: str,
        message: str,
        status: int = 400,
        field: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.field = field
        self.details = details


def not_found(what: str = "record") -> AppError:
    # B5: anything in another gym is a 404, so its existence is never revealed.
    return AppError("not_found", f"That {what} was not found.", 404)


def forbidden() -> AppError:
    return AppError("forbidden", "Your role cannot do this.", 403)


def conflict(code: str, message: str, details: dict[str, Any] | None = None) -> AppError:
    return AppError(code, message, 409, details=details)


def _body(code: str, message: str, field: str | None, details: dict[str, Any] | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "code": code,
        "message": message,
        "field": field,
        "request_id": request_id_var.get(),
    }
    if details is not None:
        # Details may hold dates and times (a stale record's newer values).
        body["details"] = jsonable_encoder(details)
    return body


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(_body(exc.code, exc.message, exc.field, exc.details), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        loc = [str(p) for p in first.get("loc", []) if p not in ("body", "query", "path")]
        # Never echo the submitted value back: it could be a mobile number or a code.
        return JSONResponse(
            _body("invalid_input", str(first.get("msg", "Check this field.")), ".".join(loc) or None),
            status_code=422,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        codes = {
            401: "not_signed_in",
            403: "forbidden",
            404: "not_found",
            405: "method_not_allowed",
        }
        return JSONResponse(
            _body(codes.get(exc.status_code, "error"), str(exc.detail), None),
            status_code=exc.status_code,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error", exc_info=exc)
        return JSONResponse(_body("server_error", "Something went wrong. Please try again.", None), status_code=500)
