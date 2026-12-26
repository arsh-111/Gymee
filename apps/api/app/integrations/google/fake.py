"""Development and tests: a pretend Google. Its consent page is the web app's /dev/google,
which sends back a code that simply holds the chosen email, name and our nonce."""

import base64
import binascii
import json
from urllib.parse import urlencode

from app.core.security import constant_time_equal
from app.integrations.google.base import GoogleIdentity, GoogleSignInError


def fake_code(email: str, name: str, nonce: str) -> str:
    """The code /dev/google sends back; tests build it the same way."""
    raw = json.dumps({"email": email, "name": name, "nonce": nonce}).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


class FakeGoogle:
    def __init__(self, app_base_url: str) -> None:
        self.app_base_url = app_base_url.rstrip("/")

    def authorization_url(self, *, state: str, nonce: str, code_challenge: str, redirect_uri: str) -> str:
        query = {"state": state, "nonce": nonce, "redirect_uri": redirect_uri}
        return f"{self.app_base_url}/dev/google?{urlencode(query)}"

    def identity_for(self, *, code: str, code_verifier: str, redirect_uri: str, nonce: str) -> GoogleIdentity:
        try:
            claims = json.loads(base64.urlsafe_b64decode(code + "=" * (-len(code) % 4)))
            email = str(claims["email"]).strip().lower()
        except (binascii.Error, ValueError, KeyError, TypeError) as exc:
            raise GoogleSignInError("not a fake Google code") from exc
        if not email or not constant_time_equal(str(claims.get("nonce", "")), nonce):
            raise GoogleSignInError("nonce does not match")
        return GoogleIdentity(subject=f"fake:{email}", email=email, name=str(claims.get("name") or "") or None)
