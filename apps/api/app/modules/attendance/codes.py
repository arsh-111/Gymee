"""Entrance codes (B8, ATT-2, MEM-8). Pure functions.

A phone code is `G1.<credential id>.<unix seconds>.<signature>`: the member's phone
signs `G1.<credential id>.<unix seconds>` with an ECDSA P-256 key that never leaves it,
and Web Crypto gives the signature as raw r||s (64 bytes). A printed card is
`C1.<128 random bits>`, and only its hash is kept anywhere. An RFID card (ATT-7) is the
number a USB reader types, 8 to 20 hex digits; it is kept as the hash of
`R1.<NUMBER>`, so the device checks it exactly like a printed card.
"""

import base64
import binascii
import hashlib
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

_QR = re.compile(r"^G1\.([0-9a-f]{32})\.(\d{1,12})\.([A-Za-z0-9_-]{86})$")
_CARD = re.compile(r"^C1\.[A-Za-z0-9_-]{22}$")
_RFID = re.compile(r"^[0-9A-Fa-f]{8,20}$")


@dataclass(frozen=True)
class QrCode:
    credential_id: UUID
    made_at: datetime
    signed_text: str
    signature: bytes


@dataclass(frozen=True)
class CardCode:
    text: str


def _b64url_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def parse_code(text: str) -> QrCode | CardCode | None:
    """What a scanned text is, or None if it is not a Gymee code."""
    text = text.strip()
    if _CARD.match(text):
        return CardCode(text)
    if _RFID.match(text):
        return rfid_code(text)
    match = _QR.match(text)
    if not match:
        return None
    signature = _b64url_decode(match.group(3))
    if len(signature) != 64:
        return None
    signed_text = text[: text.rindex(".")]
    return QrCode(UUID(match.group(1)), datetime.fromtimestamp(int(match.group(2)), UTC), signed_text, signature)


def _public_key(public_key: str) -> ec.EllipticCurvePublicKey | None:
    try:
        return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), _b64url_decode(public_key))
    except (ValueError, binascii.Error):
        return None


def is_valid_public_key(public_key: str) -> bool:
    """An uncompressed P-256 point, as Web Crypto exports it in `raw` form."""
    return _public_key(public_key) is not None


def verify_signature(code: QrCode, public_key: str) -> bool:
    key = _public_key(public_key)
    if key is None:
        return False
    r, s = int.from_bytes(code.signature[:32], "big"), int.from_bytes(code.signature[32:], "big")
    try:
        key.verify(encode_dss_signature(r, s), code.signed_text.encode(), ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return False
    return True


def is_fresh(made_at: datetime, scanned_at: datetime, *, max_age_seconds: int) -> bool:
    """ATT-2: a code is good for `max_age_seconds` either side of the scan, so a
    screenshot is useless soon after, and a phone clock a little fast still works."""
    return abs(scanned_at - made_at) <= timedelta(seconds=max_age_seconds)


def new_card_code() -> str:
    """MEM-8: a printed card's code: 128 random bits, shown once to print."""
    return "C1." + base64.urlsafe_b64encode(secrets.token_bytes(16)).rstrip(b"=").decode()


def card_hash(code: CardCode) -> str:
    return hashlib.sha256(code.text.encode()).hexdigest()


def is_rfid(text: str) -> bool:
    return bool(_RFID.match(text.strip()))


def rfid_code(number: str) -> CardCode:
    """ATT-7: readers differ in letter case, so the number is kept in capitals."""
    return CardCode("R1." + number.strip().upper())
