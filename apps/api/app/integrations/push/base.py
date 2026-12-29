from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Notification:
    title: str
    body: str
    # The app's screen a tap opens, and the gym it is about, for a person in two gyms.
    path: str
    gym_id: str


class PushProvider(Protocol):
    def send(self, token: str, notification: Notification) -> bool:
        """Show it on one phone. Returns False when that phone no longer has the app, so its
        token can be forgotten. Must not raise: the WhatsApp message has already gone out."""
        ...
