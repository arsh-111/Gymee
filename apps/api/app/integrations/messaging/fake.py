"""Development and test messaging: writes each message to a file shown at /dev/inbox."""

import json
import threading
from pathlib import Path
from typing import Any

from app.core.clock import clock
from app.core.ids import new_id
from app.integrations.messaging.base import OutgoingMessage, SendResult

_lock = threading.Lock()


def add_to_dev_inbox(path: str, entry: dict[str, Any]) -> str:
    """Write one message with its time and a new id, which is returned."""
    message_id = f"fake-{new_id()}"
    inbox = Path(path)
    with _lock:
        inbox.parent.mkdir(parents=True, exist_ok=True)
        with inbox.open("a", encoding="utf-8") as file:
            file.write(json.dumps({"id": message_id, **entry, "sent_at": clock.now().isoformat()}) + "\n")
    return message_id


class FakeMessaging:
    def __init__(self, path: str, channel: str) -> None:
        self.path = path
        self.channel = channel

    def send(self, message: OutgoingMessage) -> SendResult:
        # A number ending in 0000 always fails, so tests and demos can show failures.
        if message.to_mobile.endswith("0000"):
            return SendResult(status="failed", error="fake provider refused the number")
        entry = {
            "channel": self.channel,
            "to": message.to_mobile,
            "template": message.template,
            "params": message.params,
            "text": message.text,
            "document_url": message.document_url,
        }
        return SendResult(status="delivered", provider_message_id=add_to_dev_inbox(self.path, entry))


def read_dev_inbox(path: str, limit: int = 100) -> list[dict[str, Any]]:
    inbox = Path(path)
    if not inbox.exists():
        return []
    lines = inbox.read_text(encoding="utf-8").splitlines()[-limit:]
    return [json.loads(line) for line in reversed(lines)]
