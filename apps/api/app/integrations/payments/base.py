"""The payment gateway behind one interface (B3): Razorpay in production, a fake in
development and tests. Amounts are whole paise (rule 3)."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


class GatewayError(Exception):
    """The gateway refused a request or could not be reached."""


@dataclass(frozen=True)
class Customer:
    name: str
    mobile: str
    email: str


@dataclass(frozen=True)
class LinkRequest:
    reference: str
    amount_paise: int
    description: str
    customer: Customer
    notes: dict[str, str]
    expires_at: datetime
    callback_url: str


@dataclass(frozen=True)
class CreatedLink:
    provider_link_id: str
    url: str


@dataclass(frozen=True)
class MandateRequest:
    reference: str
    # The most one debit may take: the fee the member approves.
    max_amount_paise: int
    description: str
    customer: Customer
    notes: dict[str, str]
    expires_at: datetime


@dataclass(frozen=True)
class CreatedMandate:
    provider_request_id: str
    provider_order_id: str | None
    provider_customer_id: str | None
    url: str


@dataclass(frozen=True)
class DebitRequest:
    reference: str
    amount_paise: int
    description: str
    customer: Customer
    provider_customer_id: str | None
    provider_token_id: str
    notes: dict[str, str]


@dataclass(frozen=True)
class GatewayPayment:
    id: str
    amount_paise: int
    # authorized, captured, failed or refunded, as the gateway says.
    status: str
    method: str | None
    paid_at: datetime
    order_id: str | None = None
    token_id: str | None = None
    customer_id: str | None = None
    notes: dict[str, str] = field(default_factory=dict)
    error: str | None = None


@dataclass(frozen=True)
class LinkState:
    status: str
    payments: list[GatewayPayment]


class PaymentGateway(Protocol):
    def create_link(self, request: LinkRequest) -> CreatedLink:
        """A hosted page where the member pays one amount."""
        ...

    def link_state(self, provider_link_id: str) -> LinkState:
        """For the daily comparison: a link's status and its payments."""
        ...

    def create_mandate(self, request: MandateRequest) -> CreatedMandate:
        """A page where the member approves UPI AutoPay in their UPI app."""
        ...

    def request_debit(self, request: DebitRequest) -> str:
        """Ask for one AutoPay debit. Returns the gateway's order id. The result arrives
        later by webhook: the bank must tell the member 24 hours before (Part A)."""
        ...

    def order_payments(self, provider_order_id: str) -> list[GatewayPayment]:
        """For the daily comparison: the payments made against one order."""
        ...

    def cancel_mandate(self, provider_customer_id: str | None, provider_token_id: str) -> None:
        """Stop AutoPay at the gateway."""
        ...

    def payments_between(self, gym_id: str, start: datetime, end: datetime) -> list[GatewayPayment]:
        """For the daily comparison: every payment the gateway holds for this gym."""
        ...
