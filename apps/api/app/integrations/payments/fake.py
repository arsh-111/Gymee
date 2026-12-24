"""Development and test gateway. Keeps a ledger file instead of calling Razorpay, and
completes payments only when someone acts on /dev/pay/{id} (or a test calls complete()).
Its webhooks have Razorpay's shape and signature, so they take the real path in."""

import json
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.core.clock import clock
from app.integrations.payments.base import (
    CreatedLink,
    CreatedMandate,
    DebitRequest,
    GatewayError,
    GatewayPayment,
    LinkRequest,
    LinkState,
    MandateRequest,
)
from app.integrations.payments.events import payment_from, sign

_lock = threading.Lock()
# The approval payment Razorpay takes when a member approves UPI AutoPay.
APPROVAL_PAISE = 100
OUTCOMES = {"link": ("pay", "expire"), "mandate": ("approve", "reject", "cancel"), "order": ("pay", "fail")}


@dataclass(frozen=True)
class SignedWebhook:
    body: bytes
    signature: str
    event_id: str


def _id(prefix: str) -> str:
    return f"{prefix}_fake{uuid4().hex[:14]}"


class FakeGateway:
    def __init__(self, path: str, base_url: str, webhook_secret: str) -> None:
        self.path = Path(path)
        self.base_url = base_url.rstrip("/")
        self.webhook_secret = webhook_secret

    # --- The ledger ---------------------------------------------------------------

    def _write(self, record: dict[str, Any]) -> dict[str, Any]:
        with _lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as ledger:
                ledger.write(json.dumps(record) + "\n")
        return record

    def records(self) -> dict[str, dict[str, Any]]:
        """Every record by id, the latest version of each."""
        if not self.path.exists():
            return {}
        found: dict[str, dict[str, Any]] = {}
        for line in self.path.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            found[record["id"]] = record
        return found

    def find(self, record_id: str) -> dict[str, Any]:
        record = self.records().get(record_id)
        if record is None:
            raise GatewayError(f"unknown id {record_id}")
        return record

    def _payment(self, **fields: Any) -> dict[str, Any]:
        record = {
            "type": "payment",
            "id": _id("pay"),
            "entity": "payment",
            "method": "upi",
            "created_at": int(clock.now().timestamp()),
            "notes": {},
            **fields,
        }
        return self._write(record)

    # --- PaymentGateway -----------------------------------------------------------

    def create_link(self, request: LinkRequest) -> CreatedLink:
        link_id = _id("plink")
        self._write(
            {
                "type": "link",
                "id": link_id,
                "reference_id": request.reference,
                "amount": request.amount_paise,
                "description": request.description,
                "customer": request.customer.name,
                "notes": request.notes,
                "expire_by": int(request.expires_at.timestamp()),
                "callback_url": request.callback_url,
                "status": "created",
            }
        )
        return CreatedLink(provider_link_id=link_id, url=f"{self.base_url}/dev/pay/{link_id}")

    def link_state(self, provider_link_id: str) -> LinkState:
        link = self.find(provider_link_id)
        payments = [
            payment_from(r)
            for r in self.records().values()
            if r["type"] == "payment" and r.get("link_id") == provider_link_id
        ]
        return LinkState(status=link["status"], payments=payments)

    def create_mandate(self, request: MandateRequest) -> CreatedMandate:
        request_id, order_id, customer_id = _id("inv"), _id("order"), _id("cust")
        self._write(
            {
                "type": "mandate",
                "id": request_id,
                "order_id": order_id,
                "customer_id": customer_id,
                "amount": APPROVAL_PAISE,
                "max_amount": request.max_amount_paise,
                "description": request.description,
                "customer": request.customer.name,
                "notes": request.notes,
                "status": "issued",
                "token_id": None,
            }
        )
        return CreatedMandate(
            provider_request_id=request_id,
            provider_order_id=order_id,
            provider_customer_id=customer_id,
            url=f"{self.base_url}/dev/pay/{request_id}",
        )

    def request_debit(self, request: DebitRequest) -> str:
        order_id = _id("order")
        self._write(
            {
                "type": "order",
                "id": order_id,
                "amount": request.amount_paise,
                "description": request.description,
                "customer": request.customer.name,
                "customer_id": request.provider_customer_id,
                "token_id": request.provider_token_id,
                "notes": request.notes,
                "status": "created",
            }
        )
        return order_id

    def order_payments(self, provider_order_id: str) -> list[GatewayPayment]:
        return [
            payment_from(r)
            for r in self.records().values()
            if r["type"] == "payment" and r.get("order_id") == provider_order_id
        ]

    def cancel_mandate(self, provider_customer_id: str | None, provider_token_id: str) -> None:
        for record in self.records().values():
            if record["type"] == "mandate" and record.get("token_id") == provider_token_id:
                self._write({**record, "status": "cancelled"})
                return
        raise GatewayError(f"unknown token {provider_token_id}")

    def payments_between(self, gym_id: str, start: datetime, end: datetime) -> list[GatewayPayment]:
        found = []
        for record in self.records().values():
            if record["type"] != "payment" or record["notes"].get("gym_id") != gym_id:
                continue
            payment = payment_from(record)
            if start <= payment.paid_at < end:
                found.append(payment)
        return found

    # --- What a person does on the fake checkout page -----------------------------

    def complete(self, record_id: str, outcome: str) -> tuple[list[SignedWebhook], str | None]:
        """Act on a link, an AutoPay approval or a debit as the member or their bank
        would. Returns the webhooks the gateway sends, and where the browser goes next."""
        record = self.find(record_id)
        if outcome not in OUTCOMES.get(record["type"], ()):
            raise GatewayError(f"{outcome} does not apply to a {record['type']}")
        if record["type"] == "link":
            return self._complete_link(record, outcome), record["callback_url"]
        if record["type"] == "mandate":
            return self._complete_mandate(record, outcome), None
        return self._complete_order(record, outcome), None

    def _complete_link(self, link: dict[str, Any], outcome: str) -> list[SignedWebhook]:
        if link["status"] != "created":
            raise GatewayError(f"link is {link['status']}")
        if outcome == "expire":
            link = self._write({**link, "status": "expired"})
            return [self._webhook("payment_link.expired", payment_link=link)]
        order_id = _id("order")
        payment = self._payment(
            amount=link["amount"], status="captured", order_id=order_id, link_id=link["id"], notes=link["notes"]
        )
        link = self._write({**link, "status": "paid", "order_id": order_id})
        return [self._webhook("payment_link.paid", payment_link=link, payment=payment, order={"id": order_id})]

    def _complete_mandate(self, mandate: dict[str, Any], outcome: str) -> list[SignedWebhook]:
        if outcome == "cancel":
            if mandate["status"] != "confirmed":
                raise GatewayError("only an approved mandate can be cancelled")
            self._write({**mandate, "status": "cancelled"})
            return [self._webhook("token.cancelled", token={"id": mandate["token_id"]})]
        if mandate["status"] != "issued":
            raise GatewayError(f"approval is {mandate['status']}")
        token_id = _id("token")
        is_approved = outcome == "approve"
        payment = self._payment(
            amount=mandate["amount"],
            status="captured" if is_approved else "failed",
            order_id=mandate["order_id"],
            token_id=token_id,
            customer_id=mandate["customer_id"],
            notes=mandate["notes"],
            error_description=None if is_approved else "The member declined in their UPI app",
        )
        self._write({**mandate, "status": "confirmed" if is_approved else "rejected", "token_id": token_id})
        return [
            self._webhook("payment.captured" if is_approved else "payment.failed", payment=payment),
            self._webhook("token.confirmed" if is_approved else "token.rejected", token={"id": token_id}),
        ]

    def _complete_order(self, order: dict[str, Any], outcome: str) -> list[SignedWebhook]:
        if order["status"] != "created":
            raise GatewayError(f"debit is {order['status']}")
        is_paid = outcome == "pay"
        payment = self._payment(
            amount=order["amount"],
            status="captured" if is_paid else "failed",
            order_id=order["id"],
            token_id=order["token_id"],
            customer_id=order["customer_id"],
            notes=order["notes"],
            error_description=None if is_paid else "Not enough money in the account",
        )
        self._write({**order, "status": "paid" if is_paid else "attempted"})
        return [self._webhook("payment.captured" if is_paid else "payment.failed", payment=payment)]

    def _webhook(self, event: str, **entities: dict[str, Any]) -> SignedWebhook:
        body = {
            "entity": "event",
            "event": event,
            "contains": list(entities),
            "payload": {name: {"entity": entity} for name, entity in entities.items()},
            "created_at": int(clock.now().timestamp()),
        }
        raw = json.dumps(body).encode()
        return SignedWebhook(body=raw, signature=sign(raw, self.webhook_secret), event_id=_id("evt"))
