import pytest
from starlette.requests import Request

from app.core.context import client_ip
from app.core.settings import get_settings


def request_from(peer: str, forwarded_for: str | None = None) -> Request:
    headers = [(b"x-forwarded-for", forwarded_for.encode())] if forwarded_for else []
    return Request({"type": "http", "headers": headers, "client": (peer, 50000)})


def test_an_address_the_caller_wrote_into_forwarded_for_is_ignored() -> None:
    # The load balancer added the real address after the one the caller made up.
    assert client_ip(request_from("172.18.0.3", "6.6.6.6, 203.0.113.9")) == "203.0.113.9"


def test_the_web_app_s_own_entry_is_used_when_the_caller_sent_none() -> None:
    assert client_ip(request_from("172.18.0.3", "203.0.113.9")) == "203.0.113.9"


def test_forwarded_for_from_outside_our_network_is_not_believed() -> None:
    assert client_ip(request_from("8.8.8.8", "203.0.113.9")) == "8.8.8.8"
    assert client_ip(request_from("172.18.0.3")) == "172.18.0.3"


def test_with_a_cdn_in_front_the_entry_two_from_the_end_is_the_caller(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "FORWARDED_FOR_HOPS", 2)
    assert client_ip(request_from("10.0.0.2", "6.6.6.6, 203.0.113.9, 104.16.0.1")) == "203.0.113.9"
