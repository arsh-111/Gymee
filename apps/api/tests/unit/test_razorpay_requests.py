"""The Razorpay adapter sends the documented request shapes. Not exercised against the
live service (no test keys); HTTP is replaced here."""

from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from app.integrations.payments import razorpay
from app.integrations.payments.base import Customer, DebitRequest, GatewayError, LinkRequest, MandateRequest

CUSTOMER = Customer(name="Rohan", mobile="+919800000004", email="void@razorpay.com")
EXPIRES = datetime(2027, 1, 1, tzinfo=UTC)


class Recorder:
    def __init__(self, answers: list[dict[str, Any]], status: int = 200) -> None:
        self.answers = answers
        self.status = status
        self.calls: list[tuple[str, str, Any, Any]] = []

    def __call__(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        self.calls.append((method, url.removeprefix(razorpay.API_URL), kwargs.get("json"), kwargs.get("params")))
        assert kwargs["auth"] == ("rzp_test_key", "secret")
        return httpx.Response(self.status, json=self.answers.pop(0) if self.answers else {})


@pytest.fixture
def gateway() -> razorpay.RazorpayGateway:
    return razorpay.RazorpayGateway("rzp_test_key", "secret", "gym-1")


def test_a_link_asks_for_our_reference_no_razorpay_messages_and_an_expiry(
    gateway: razorpay.RazorpayGateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    http = Recorder([{"id": "plink_1", "short_url": "https://rzp.io/i/abc"}])
    monkeypatch.setattr(razorpay.httpx, "request", http)
    request = LinkRequest("ref-1", 250000, "Fee", CUSTOMER, {"gym_id": "gym-1"}, EXPIRES, "https://gym/fees?paid=1")
    created = gateway.create_link(request)
    assert (created.provider_link_id, created.url) == ("plink_1", "https://rzp.io/i/abc")
    ((method, path, body, _),) = http.calls
    assert (method, path) == ("POST", "/payment_links")
    assert body["reference_id"] == "ref-1" and body["amount"] == 250000 and body["currency"] == "INR"
    assert body["notify"] == {"sms": False, "email": False} and body["callback_method"] == "get"
    assert body["expire_by"] == int(EXPIRES.timestamp())


def test_autopay_approval_debit_and_cancel_use_the_upi_recurring_endpoints(
    gateway: razorpay.RazorpayGateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    http = Recorder(
        [
            {"id": "inv_1", "order_id": "order_1", "customer_id": "cust_1", "short_url": "https://rzp.io/i/m"},
            {"id": "order_2"},
            {"razorpay_payment_id": "pay_2"},
            {"status": "cancellation_initiated"},
        ]
    )
    monkeypatch.setattr(razorpay.httpx, "request", http)
    approval = gateway.create_mandate(MandateRequest("m-1", 250000, "AutoPay", CUSTOMER, {}, EXPIRES))
    assert (approval.provider_order_id, approval.provider_customer_id) == ("order_1", "cust_1")
    debit = DebitRequest("d-1", 250000, "Renewal", CUSTOMER, "cust_1", "token_1", {"debit_id": "d-1"})
    assert gateway.request_debit(debit) == "order_2"
    gateway.cancel_mandate("cust_1", "token_1")
    paths = [(method, path) for method, path, _, _ in http.calls]
    assert paths == [
        ("POST", "/subscription_registration/auth_links"),
        ("POST", "/orders"),
        ("POST", "/payments/create/recurring"),
        ("PUT", "/customers/cust_1/tokens/token_1/cancel"),
    ]
    registration = http.calls[0][2]["subscription_registration"]
    assert registration == {"method": "upi", "max_amount": 250000, "frequency": "as_presented"}
    recurring = http.calls[2][2]
    assert recurring["token"] == "token_1" and recurring["recurring"] is True and recurring["order_id"] == "order_2"


def test_listing_payments_pages_through_and_only_for_the_account_gym(
    gateway: razorpay.RazorpayGateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    item = {"id": "pay_1", "amount": 100, "status": "captured", "method": "upi", "created_at": 1767000000}
    http = Recorder([{"items": [item] * razorpay.PAGE_SIZE}, {"items": [item]}])
    monkeypatch.setattr(razorpay.httpx, "request", http)
    found = gateway.payments_between("gym-1", EXPIRES, EXPIRES)
    assert len(found) == razorpay.PAGE_SIZE + 1
    assert [params["skip"] for _, _, _, params in http.calls] == [0, razorpay.PAGE_SIZE]
    assert gateway.payments_between("another-gym", EXPIRES, EXPIRES) == []


def test_a_refusal_becomes_a_gateway_error_naming_the_problem(
    gateway: razorpay.RazorpayGateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    http = Recorder([{"error": {"description": "expire_by must be 15 minutes ahead"}}], status=400)
    monkeypatch.setattr(razorpay.httpx, "request", http)
    with pytest.raises(GatewayError, match="http 400: expire_by"):
        gateway.create_link(LinkRequest("r", 100, "d", CUSTOMER, {}, EXPIRES, "https://x"))
