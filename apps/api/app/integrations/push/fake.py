"""Development and tests: each notification is written beside the messages, shown at /dev/inbox."""

from app.integrations.messaging import add_to_dev_inbox
from app.integrations.push.base import Notification


class FakePush:
    def __init__(self, path: str) -> None:
        self.path = path

    def send(self, token: str, notification: Notification) -> bool:
        add_to_dev_inbox(
            self.path,
            {
                "channel": "app",
                "to": token,
                "template": "notification",
                "title": notification.title,
                "text": notification.body,
                "params": {"path": notification.path, "gym_id": notification.gym_id},
                "document_url": None,
            },
        )
        # Tests and demos: a token starting "gone" is a phone that no longer has the app.
        return not token.startswith("gone")
