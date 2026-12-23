from dataclasses import dataclass, field
from typing import Literal, Protocol

from app.integrations.messaging.templates import render


@dataclass(frozen=True)
class OutgoingMessage:
    to_mobile: str
    template: str
    params: dict[str, str] = field(default_factory=dict)
    # A link to a file such as a receipt PDF, sent with the message.
    document_url: str | None = None

    @property
    def text(self) -> str:
        return render(self.template, self.params)


@dataclass(frozen=True)
class SendResult:
    status: Literal["sent", "delivered", "failed"]
    provider_message_id: str | None = None
    error: str | None = None
    cost_paise: int = 0


class MessagingProvider(Protocol):
    channel: str

    def send(self, message: OutgoingMessage) -> SendResult:
        """Send one message. Must not raise for a provider refusal: return `failed`."""
        ...
