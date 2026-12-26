"""Google sign-in behind one interface (AUTH-7, B3). Off unless GOOGLE_SIGN_IN_PROVIDER says otherwise."""

from functools import lru_cache

from app.core.settings import get_settings
from app.integrations.google.base import GoogleIdentity, GoogleSignIn, GoogleSignInError


@lru_cache
def get_google_sign_in() -> GoogleSignIn | None:
    """The configured provider, or None when Google sign-in is off."""
    settings = get_settings()
    if settings.GOOGLE_SIGN_IN_PROVIDER == "google":
        from app.integrations.google.oauth import GoogleOAuth

        return GoogleOAuth(settings.GOOGLE_CLIENT_ID, settings.GOOGLE_CLIENT_SECRET)
    if settings.GOOGLE_SIGN_IN_PROVIDER == "fake":
        from app.integrations.google.fake import FakeGoogle

        return FakeGoogle(settings.APP_BASE_URL)
    return None


__all__ = ["GoogleIdentity", "GoogleSignIn", "GoogleSignInError", "get_google_sign_in"]
