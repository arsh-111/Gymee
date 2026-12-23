"""JSON logs with personal data removed (B11).

Mobile numbers, codes, tokens and coordinates must never reach a log line (ATT-20).
The redaction runs on the final text, so it also covers exception messages.
"""

import json
import logging
import re
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_REDACTIONS = [
    # Coordinates: a decimal number with 4+ places is treated as a coordinate.
    (re.compile(r"-?\d{1,3}\.\d{4,}"), "[coord]"),
    # Indian mobile numbers, with or without +91.
    (re.compile(r"(\+?91[\s-]?)?[6-9]\d{9}"), "[mobile]"),
    (re.compile(r"(?i)(bearer\s+)[\w.\-]+"), r"\1[token]"),
    (
        re.compile(
            r'(?i)("?(?:code|otp|password|token|secret|latitude|longitude|lat|lng)"?\s*[:=]\s*)"?[^",\s}]+'
        ),
        r"\1[hidden]",
    ),
]


def redact(text: str) -> str:
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": request_id_var.get(),
            "message": redact(record.getMessage()),
        }
        if record.exc_info:
            entry["error"] = redact(self.formatException(record.exc_info))
        return json.dumps(entry)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # Uvicorn's access log prints full query strings; ours below logs path and status only.
    logging.getLogger("uvicorn.access").disabled = True


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
