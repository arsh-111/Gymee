"""What the app needs from a Google sign-in provider (AUTH-7, B3)."""

from dataclasses import dataclass
from typing import Protocol


class GoogleSignInError(Exception):
    """Google refused the sign-in, or its answer could not be trusted."""


@dataclass(frozen=True)
class GoogleIdentity:
    # Google's lasting id for the account; emails can change hands, this never does.
    subject: str
    # Only when Google has verified it.
    email: str | None
    name: str | None


class GoogleSignIn(Protocol):
    def authorization_url(self, *, state: str, nonce: str, code_challenge: str, redirect_uri: str) -> str:
        """Where to send the browser so the person can choose their Google account."""
        ...

    def identity_for(self, *, code: str, code_verifier: str, redirect_uri: str, nonce: str) -> GoogleIdentity:
        """Swap the code Google sent back for the person's identity.
        @raises GoogleSignInError when Google refuses or the answer does not check out."""
        ...
