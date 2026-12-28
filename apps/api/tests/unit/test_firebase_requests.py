"""The Firebase adapter sends the documented request shapes. Not exercised against the live
service (no Firebase project yet); HTTP is replaced here."""

import json
from string import Formatter
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.integrations.messaging.templates import POP_UPS, TEMPLATES
from app.integrations.push import Notification, firebase

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ACCOUNT = json.dumps(
    {
        "project_id": "jymee-test",
        "client_email": "sender@jymee-test.iam.gserviceaccount.com",
        "private_key": KEY.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        ).decode(),
    }
)
NEWS = Notification(title="Iron House Gym", body="Your membership ends today.", path="/fees", gym_id="gym-1")


class Google:
    """Answers the token request, then each send with the given status and body."""

    def __init__(self, status: int = 200, body: dict[str, Any] | None = None) -> None:
        self.status, self.body = status, body or {}
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, url: str, **kwargs: Any) -> httpx.Response:
        self.calls.append((url, kwargs))
        request = httpx.Request("POST", url)
        if url == firebase.TOKEN_URL:
            return httpx.Response(200, json={"access_token": "access-1", "expires_in": 3600}, request=request)
        return httpx.Response(self.status, json=self.body, request=request)


def send(monkeypatch: pytest.MonkeyPatch, google: Google, times: int = 1) -> list[bool]:
    monkeypatch.setattr(firebase.httpx, "post", google)
    provider = firebase.FirebaseMessaging(ACCOUNT)
    return [provider.send("phone-1", NEWS) for _ in range(times)]


def test_a_notification_asks_for_access_once_and_names_the_phone_the_words_and_the_screen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    google = Google()
    assert send(monkeypatch, google, times=2) == [True, True]
    assert [url for url, _ in google.calls] == [
        "https://oauth2.googleapis.com/token",
        "https://fcm.googleapis.com/v1/projects/jymee-test/messages:send",
        "https://fcm.googleapis.com/v1/projects/jymee-test/messages:send",
    ]
    form = google.calls[0][1]["data"]
    assert form["grant_type"] == "urn:ietf:params:oauth:grant-type:jwt-bearer"
    claims = jwt.decode(form["assertion"], KEY.public_key(), algorithms=["RS256"], audience=firebase.TOKEN_URL)
    assert claims["iss"] == "sender@jymee-test.iam.gserviceaccount.com"
    assert claims["scope"] == "https://www.googleapis.com/auth/firebase.messaging"
    assert claims["exp"] - claims["iat"] == 3600
    sent = google.calls[1][1]
    assert sent["headers"] == {"Authorization": "Bearer access-1"}
    assert sent["json"] == {
        "message": {
            "token": "phone-1",
            "notification": {"title": "Iron House Gym", "body": "Your membership ends today."},
            "data": {"path": "/fees", "gym_id": "gym-1"},
            "android": {"notification": {"channel_id": "messages"}},
        }
    }


@pytest.mark.parametrize(
    ("status", "body", "still_there"),
    [
        (404, {"error": {"status": "NOT_FOUND", "details": [{"errorCode": "UNREGISTERED"}]}}, False),
        # A wrong project also answers 404: that must not make us forget everyone's phone.
        (404, {"error": {"status": "NOT_FOUND", "message": "Requested entity was not found."}}, True),
        (503, {"error": {"status": "UNAVAILABLE"}}, True),
        (403, {"error": {"status": "PERMISSION_DENIED"}}, True),
    ],
)
def test_only_a_phone_without_the_app_is_reported_as_gone(
    monkeypatch: pytest.MonkeyPatch, status: int, body: dict[str, Any], still_there: bool
) -> None:
    assert send(monkeypatch, Google(status, body)) == [still_there]


def test_a_lost_connection_never_stops_the_message_that_was_already_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_network(url: str, **kwargs: Any) -> httpx.Response:
        raise httpx.ConnectTimeout("no network")

    monkeypatch.setattr(firebase.httpx, "post", no_network)
    assert firebase.FirebaseMessaging(ACCOUNT).send("phone-1", NEWS) is True


def test_every_pop_up_can_be_written_from_its_message_and_shows_no_link_or_code() -> None:
    def blanks(text: str) -> set[str]:
        return {field for _, field, _, _ in Formatter().parse(text) if field}

    assert POP_UPS
    for template, (text, path) in POP_UPS.items():
        assert blanks(text) <= blanks(TEMPLATES[template]) - {"link", "code"}, template
        assert path.startswith("/"), template
