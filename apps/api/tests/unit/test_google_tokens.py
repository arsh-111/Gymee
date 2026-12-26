"""AUTH-7: the checks on Google's ID token, with a key made here instead of Google's."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.integrations.google import GoogleIdentity, GoogleSignInError
from app.integrations.google.fake import FakeGoogle, fake_code
from app.integrations.google.oauth import GoogleOAuth
from app.modules.identity.rules import safe_next_path

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _google(monkeypatch: pytest.MonkeyPatch, **overrides: Any) -> GoogleOAuth:
    now = datetime.now(UTC)
    claims = {
        "iss": "https://accounts.google.com",
        "aud": "client-1",
        "sub": "1234567890",
        "email": "asha@example.com",
        "email_verified": True,
        "name": "Asha Rao",
        "nonce": "nonce-1",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=5)).timestamp()),
    } | overrides
    token = jwt.encode(claims, KEY, algorithm="RS256")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(200, json={"id_token": token}))
    google = GoogleOAuth("client-1", "secret-1")
    monkeypatch.setattr(google.keys, "get_signing_key_from_jwt", lambda _t: SimpleNamespace(key=KEY.public_key()))
    return google


def _identity(google: GoogleOAuth, nonce: str = "nonce-1") -> GoogleIdentity:
    return google.identity_for(code="c", code_verifier="v", redirect_uri="https://app/cb", nonce=nonce)


def test_a_good_token_gives_the_subject_email_and_name(monkeypatch: pytest.MonkeyPatch) -> None:
    found = _identity(_google(monkeypatch))
    assert (found.subject, found.email, found.name) == ("1234567890", "asha@example.com", "Asha Rao")


def test_an_unverified_email_is_not_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _identity(_google(monkeypatch, email_verified=False)).email is None


@pytest.mark.parametrize(
    "overrides",
    [
        {"aud": "someone-elses-client"},
        {"iss": "https://evil.example"},
        {"exp": int((datetime.now(UTC) - timedelta(minutes=1)).timestamp())},
    ],
)
def test_a_token_for_another_app_from_another_issuer_or_expired_is_refused(
    monkeypatch: pytest.MonkeyPatch, overrides: dict[str, Any]
) -> None:
    with pytest.raises(GoogleSignInError):
        _identity(_google(monkeypatch, **overrides))


def test_a_token_from_another_sign_in_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(GoogleSignInError):
        _identity(_google(monkeypatch), nonce="nonce-2")


def test_a_token_signed_by_another_key_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    google = _google(monkeypatch)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048).public_key()
    monkeypatch.setattr(google.keys, "get_signing_key_from_jwt", lambda _t: SimpleNamespace(key=other))
    with pytest.raises(GoogleSignInError):
        _identity(google)


def test_google_refusing_the_code_is_a_sign_in_error(monkeypatch: pytest.MonkeyPatch) -> None:
    google = _google(monkeypatch)
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(400, json={"error": "invalid_grant"}))
    with pytest.raises(GoogleSignInError):
        _identity(google)


def test_the_fake_checks_the_nonce_too() -> None:
    fake = FakeGoogle("http://localhost:3000")
    code = fake_code("Asha@Example.com", "Asha", "n1")
    assert (
        fake.identity_for(code=code, code_verifier="v", redirect_uri="/", nonce="n1").subject == "fake:asha@example.com"
    )
    with pytest.raises(GoogleSignInError):
        fake.identity_for(code=code, code_verifier="v", redirect_uri="/", nonce="n2")
    with pytest.raises(GoogleSignInError):
        fake.identity_for(code="not-base64-json", code_verifier="v", redirect_uri="/", nonce="n1")


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/progress", "/progress"),
        ("/plan?week=2", "/plan?week=2"),
        (None, None),
        ("", None),
        ("progress", None),
        ("//evil.example", None),
        ("/\\evil.example", None),
        ("https://evil.example", None),
        ("/ok\r\nSet-Cookie: x", None),
    ],
)
def test_only_paths_on_this_site_are_kept(path: str | None, expected: str | None) -> None:
    assert safe_next_path(path) == expected
