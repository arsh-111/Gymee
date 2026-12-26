"""Google's OAuth 2.0 authorization-code flow with PKCE, for a web server (AUTH-7).

The ID token arrives straight from Google's token endpoint over HTTPS, and is still
checked in full: signature against Google's published keys, audience, issuer, expiry
and the nonce we sent.
"""

from urllib.parse import urlencode

import httpx
import jwt

from app.core.security import constant_time_equal
from app.integrations.google.base import GoogleIdentity, GoogleSignInError

AUTHORIZATION_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 (an address, not a secret)
KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")
TIMEOUT_SECONDS = 10


class GoogleOAuth:
    def __init__(self, client_id: str, client_secret: str) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        # Google rotates its keys; the client caches them and fetches again for a new key id.
        self.keys = jwt.PyJWKClient(KEYS_URL, cache_keys=True, timeout=TIMEOUT_SECONDS)

    def authorization_url(self, *, state: str, nonce: str, code_challenge: str, redirect_uri: str) -> str:
        query = {
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "nonce": nonce,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
        return f"{AUTHORIZATION_URL}?{urlencode(query)}"

    def identity_for(self, *, code: str, code_verifier: str, redirect_uri: str, nonce: str) -> GoogleIdentity:
        try:
            response = httpx.post(
                TOKEN_URL,
                data={
                    "code": code,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                    "code_verifier": code_verifier,
                },
                timeout=TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as exc:
            raise GoogleSignInError(f"token endpoint unreachable: {exc}") from exc
        if response.status_code != 200:
            raise GoogleSignInError(f"token endpoint answered {response.status_code}")
        id_token = response.json().get("id_token")
        if not isinstance(id_token, str):
            raise GoogleSignInError("no id_token in Google's answer")
        try:
            key = self.keys.get_signing_key_from_jwt(id_token)
            # Expiry uses the real clock on purpose: Google set it against real time.
            claims = jwt.decode(id_token, key.key, algorithms=["RS256"], audience=self.client_id, issuer=ISSUERS)
        except jwt.PyJWTError as exc:
            raise GoogleSignInError(f"id_token rejected: {exc}") from exc
        if not constant_time_equal(str(claims.get("nonce", "")), nonce):
            raise GoogleSignInError("nonce does not match")
        return GoogleIdentity(
            subject=str(claims["sub"]),
            email=claims.get("email") if claims.get("email_verified") is True else None,
            name=claims.get("name"),
        )
