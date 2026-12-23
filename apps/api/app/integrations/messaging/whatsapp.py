"""WhatsApp Business Cloud API. Needs an approved template for each name in templates.py.

Not exercised against the live service: no account or token has been supplied.
"""

import httpx

from app.core.logging import get_logger
from app.integrations.messaging.base import OutgoingMessage, SendResult

log = get_logger(__name__)
GRAPH_URL = "https://graph.facebook.com/v21.0"


class WhatsAppCloud:
    channel = "whatsapp"

    def __init__(self, phone_number_id: str, access_token: str) -> None:
        self.phone_number_id = phone_number_id
        self.access_token = access_token

    def send(self, message: OutgoingMessage) -> SendResult:
        components: list[dict[str, object]] = [
            {
                "type": "body",
                "parameters": [{"type": "text", "text": v} for v in message.params.values()],
            }
        ]
        if message.document_url:
            components.insert(
                0,
                {
                    "type": "header",
                    "parameters": [{"type": "document", "document": {"link": message.document_url}}],
                },
            )
        payload = {
            "messaging_product": "whatsapp",
            "to": message.to_mobile.lstrip("+"),
            "type": "template",
            "template": {
                "name": message.template,
                "language": {"code": "en"},
                "components": components,
            },
        }
        try:
            response = httpx.post(
                f"{GRAPH_URL}/{self.phone_number_id}/messages",
                json=payload,
                headers={"Authorization": f"Bearer {self.access_token}"},
                timeout=10,
            )
        except httpx.HTTPError as exc:
            log.warning("whatsapp send failed: %s", type(exc).__name__)
            return SendResult(status="failed", error=type(exc).__name__)
        if response.status_code >= 400:
            return SendResult(status="failed", error=f"http {response.status_code}")
        message_id = response.json().get("messages", [{}])[0].get("id")
        return SendResult(status="sent", provider_message_id=message_id)
