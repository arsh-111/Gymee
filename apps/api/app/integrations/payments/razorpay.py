"""Razorpay REST API (Release 2: PAY-6, PAY-7, NFR-5). Written against Razorpay's
documentation; not exercised against the live service, because no test keys have been
supplied. The account belongs to one gym (PAYMENTS_GYM_ID): money goes straight to it.

UPI AutoPay: the member approves a registration link, Razorpay creates a token, and each
debit is an order plus a recurring payment. Razorpay sends the pre-debit notice and debits
about 25 hours later, so results arrive by webhook.
"""

from datetime import UTC, datetime
from typing import Any

import httpx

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
from app.integrations.payments.events import payment_from

API_URL = "https://api.razorpay.com/v1"
# The approval payment when a member approves AutoPay; Razorpay's minimum is ₹1.
APPROVAL_PAISE = 100
PAGE_SIZE = 100


class RazorpayGateway:
    def __init__(self, key_id: str, key_secret: str, gym_id: str) -> None:
        self.auth = (key_id, key_secret)
        self.gym_id = gym_id

    def _call(
        self, method: str, path: str, body: dict[str, Any] | None = None, params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        try:
            response = httpx.request(method, f"{API_URL}{path}", json=body, params=params, auth=self.auth, timeout=15)
        except httpx.HTTPError as exc:
            raise GatewayError(type(exc).__name__) from exc
        if response.status_code >= 400:
            # Razorpay's error description names the field at fault; it holds no secrets.
            description = response.json().get("error", {}).get("description", "") if response.content else ""
            raise GatewayError(f"http {response.status_code}: {description}")
        result: dict[str, Any] = response.json()
        return result

    @staticmethod
    def _customer(request: LinkRequest | MandateRequest | DebitRequest) -> dict[str, str]:
        return {"name": request.customer.name, "contact": request.customer.mobile, "email": request.customer.email}

    def create_link(self, request: LinkRequest) -> CreatedLink:
        link = self._call(
            "POST",
            "/payment_links",
            {
                "amount": request.amount_paise,
                "currency": "INR",
                "description": request.description,
                # Our link id: Razorpay refuses a second link with the same reference.
                "reference_id": request.reference,
                "customer": self._customer(request),
                # The gym's own WhatsApp message carries the link (MSG-1).
                "notify": {"sms": False, "email": False},
                "reminder_enable": False,
                "notes": request.notes,
                "callback_url": request.callback_url,
                "callback_method": "get",
                "expire_by": int(request.expires_at.timestamp()),
            },
        )
        return CreatedLink(provider_link_id=link["id"], url=link["short_url"])

    def link_state(self, provider_link_id: str) -> LinkState:
        link = self._call("GET", f"/payment_links/{provider_link_id}")
        payments = [
            GatewayPayment(
                id=p["payment_id"],
                amount_paise=int(p["amount"]),
                status=p["status"],
                method=p.get("method"),
                paid_at=datetime.fromtimestamp(int(p["created_at"]), UTC),
                notes={k: str(v) for k, v in (link.get("notes") or {}).items()},
            )
            for p in link.get("payments") or []
        ]
        return LinkState(status=link["status"], payments=payments)

    def create_mandate(self, request: MandateRequest) -> CreatedMandate:
        invoice = self._call(
            "POST",
            "/subscription_registration/auth_links",
            {
                "customer": self._customer(request),
                "type": "link",
                "amount": APPROVAL_PAISE,
                "currency": "INR",
                "description": request.description,
                "subscription_registration": {
                    "method": "upi",
                    "max_amount": request.max_amount_paise,
                    # Plans run 1 to 12 months: debit when presented, not on a calendar.
                    "frequency": "as_presented",
                },
                "receipt": request.reference,
                "sms_notify": False,
                "email_notify": False,
                "expire_by": int(request.expires_at.timestamp()),
                "notes": request.notes,
            },
        )
        return CreatedMandate(
            provider_request_id=invoice["id"],
            provider_order_id=invoice.get("order_id"),
            provider_customer_id=invoice.get("customer_id"),
            url=invoice["short_url"],
        )

    def request_debit(self, request: DebitRequest) -> str:
        order = self._call(
            "POST",
            "/orders",
            {
                "amount": request.amount_paise,
                "currency": "INR",
                "payment_capture": True,
                "receipt": request.reference,
                "notes": request.notes,
            },
        )
        self._call(
            "POST",
            "/payments/create/recurring",
            {
                "email": request.customer.email,
                "contact": request.customer.mobile,
                "amount": request.amount_paise,
                "currency": "INR",
                "order_id": order["id"],
                "customer_id": request.provider_customer_id,
                "token": request.provider_token_id,
                "recurring": True,
                "method": "upi",
                "description": request.description,
                "notes": request.notes,
            },
        )
        return str(order["id"])

    def order_payments(self, provider_order_id: str) -> list[GatewayPayment]:
        found = self._call("GET", f"/orders/{provider_order_id}/payments")
        return [payment_from(item) for item in found.get("items", [])]

    def cancel_mandate(self, provider_customer_id: str | None, provider_token_id: str) -> None:
        # Not DELETE .../tokens/{id}: that only forgets the token and leaves the mandate.
        self._call("PUT", f"/customers/{provider_customer_id}/tokens/{provider_token_id}/cancel")

    def payments_between(self, gym_id: str, start: datetime, end: datetime) -> list[GatewayPayment]:
        if gym_id != self.gym_id:
            return []
        found: list[GatewayPayment] = []
        while True:
            page = self._call(
                "GET",
                "/payments",
                params={
                    "from": int(start.timestamp()),
                    "to": int(end.timestamp()),
                    "count": PAGE_SIZE,
                    "skip": len(found),
                },
            )
            items = page.get("items", [])
            found.extend(payment_from(item) for item in items)
            if len(items) < PAGE_SIZE:
                return found
