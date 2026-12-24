"""Error tracking and team alerts (NFR-9).

With ERROR_TRACKING_DSN set, unhandled errors and error-level log lines (a job that has
failed for good, a team alert) go to a service that speaks Sentry's protocol: Sentry
itself or a self-hosted GlitchTip. Without it they stay in the logs.

Reports are cleaned like the logs (B11, ATT-20): no request bodies, query strings,
cookies, headers or local variables, and the redaction runs on every text field sent.
"""

from datetime import date
from typing import Any, cast

from app.core.clock import clock
from app.core.logging import get_logger, redact
from app.core.settings import get_settings

log = get_logger("alerts")
_alerted: dict[str, date] = {}


def start_error_tracking(component: str, *, dsn: str | None = None, transport: Any = None) -> bool:
    """Start reporting for "api" or "worker". Returns whether reporting is on. `transport`
    is for tests, which capture reports instead of sending them."""
    settings = get_settings()
    dsn = dsn if dsn is not None else settings.ERROR_TRACKING_DSN
    if not dsn:
        return False
    import sentry_sdk

    sentry_sdk.init(
        dsn=dsn,
        transport=transport,
        environment=settings.APP_ENV,
        server_name=component,
        # Collect nothing about people or requests: stack frame variables can hold
        # coordinates, and bodies, headers and query strings numbers and codes.
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "off"}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "stack_frame_variables": False,
            "database_query_data": False,
        },
        max_request_body_size="never",
        # The SDK types these with its own private TypedDicts; the functions take plain dicts.
        before_send=cast(Any, clean_report),
        before_breadcrumb=cast(Any, clean_report),
        traces_sample_rate=0.0,
    )
    return True


def clean_report(report: dict[str, Any], hint: Any = None) -> dict[str, Any]:
    """Keep only the method and path of a request, and redact every text field. Ids and
    times are left alone: the patterns would match a timestamp or a long hex id."""
    request = report.get("request")
    if isinstance(request, dict):
        report["request"] = {"method": request.get("method"), "url": str(request.get("url") or "").split("?")[0]}
    for key in ("message", "extra", "data", "logentry"):
        if key in report:
            report[key] = _redacted(report[key])
    for exception in (report.get("exception") or {}).get("values") or []:
        exception["value"] = _redacted(exception.get("value"))
    for crumb in (report.get("breadcrumbs") or {}).get("values") or []:
        crumb.update(clean_report(crumb))
    report.pop("user", None)
    return report


def _redacted(value: Any) -> Any:
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {key: _redacted(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_redacted(item) for item in value]
    return value


def alert(key: str, message: str) -> bool:
    """Tell the team: an error-level line, which the error tracker turns into a notice.
    Once a day per key in each worker, so a device silent all afternoon raises one alert,
    not one every check. Returns whether it was raised. Never put personal data in it."""
    today = clock.now().date()
    if _alerted.get(key) == today:
        return False
    _alerted[key] = today
    log.error("alert: %s", message)
    return True
