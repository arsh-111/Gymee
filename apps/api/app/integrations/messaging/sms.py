"""SMS through MSG91 (Release 2, MSG-6). Needs DLT registration of the sender and
every template first. Not exercised against the live service: no account supplied."""

import httpx

from app.integrations.messaging.base import OutgoingMessage, SendResult

MSG91_URL = "https://control.msg91.com/api/v5/flow/"


class Msg91Sms:
    channel = "sms"

    def __init__(self, api_key: str, sender_id: str, template_ids: dict[str, str]) -> None:
        self.api_key = api_key
        self.sender_id = sender_id
        # SMS_TEMPLATE_IDS: the DLT template registered for each message template.
        self.template_ids = template_ids

    def send(self, message: OutgoingMessage) -> SendResult:
        template_id = self.template_ids.get(message.template)
        if template_id is None:
            return SendResult(status="failed", error=f"no DLT template registered for {message.template}")
        payload = {
            "template_id": template_id,
            "sender": self.sender_id,
            "recipients": [{"mobiles": message.to_mobile.lstrip("+"), **message.params}],
        }
        try:
            response = httpx.post(MSG91_URL, json=payload, headers={"authkey": self.api_key}, timeout=10)
        except httpx.HTTPError as exc:
            return SendResult(status="failed", error=type(exc).__name__)
        if response.status_code >= 400:
            return SendResult(status="failed", error=f"http {response.status_code}")
        return SendResult(status="sent", provider_message_id=response.json().get("request_id"))
