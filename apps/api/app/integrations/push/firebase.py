"""Firebase Cloud Messaging, the service Android phones get notifications through.

HTTP v1: https://firebase.google.com/docs/reference/fcm/rest/v1/projects.messages
"""

import json

import httpx
import jwt

from app.core.clock import clock
from app.core.monitoring import alert
from app.integrations.push.base import Notification

TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 (an address, not a secret)
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
ACCESS_SECONDS = 3600
# The channel the app creates (apps/web/src/lib/notifications.ts).
CHANNEL_ID = "messages"
TIMEOUT_SECONDS = 10


class FirebaseMessaging:
    def __init__(self, service_account: str) -> None:
        """`service_account` is the JSON key file Firebase gives for a service account."""
        account = json.loads(service_account)
        self.sender = account["client_email"]
        self.key = account["private_key"]
        self.url = f"https://fcm.googleapis.com/v1/projects/{account['project_id']}/messages:send"
        self.access_token = ""
        self.access_until = 0.0

    def send(self, token: str, notification: Notification) -> bool:
        message = {
            "token": token,
            "notification": {"title": notification.title, "body": notification.body},
            "data": {"path": notification.path, "gym_id": notification.gym_id},
            "android": {"notification": {"channel_id": CHANNEL_ID}},
        }
        try:
            response = httpx.post(
                self.url,
                json={"message": message},
                headers={"Authorization": f"Bearer {self._access()}"},
                timeout=TIMEOUT_SECONDS,
            )
            # A wrong project answers 404 too, so the status alone is not enough.
            if response.status_code == 404 and "UNREGISTERED" in response.text:
                return False
            response.raise_for_status()
        except httpx.HTTPError as exc:
            # NFR-9: wrong settings fail every notification, so the team hears once a day.
            alert("phone-notifications", f"phone notifications are failing: {exc}")
        return True

    def _access(self) -> str:
        """The key signs a short claim, which Google swaps for access that lasts an hour."""
        now = clock.now().timestamp()
        if now >= self.access_until:
            claims = {
                "iss": self.sender,
                "scope": SCOPE,
                "aud": TOKEN_URL,
                "iat": int(now),
                "exp": int(now) + ACCESS_SECONDS,
            }
            response = httpx.post(
                TOKEN_URL,
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                    "assertion": jwt.encode(claims, self.key, algorithm="RS256"),
                },
                timeout=TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            answer = response.json()
            self.access_token = answer["access_token"]
            # Renewed five minutes early, so it cannot run out on the way.
            self.access_until = now + answer["expires_in"] - 300
        return self.access_token
