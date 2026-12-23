"""ATT-2 and MEM-8: reading and checking entrance codes, written before the code."""

import base64
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

from app.modules.attendance.codes import (
    CardCode,
    QrCode,
    card_hash,
    is_fresh,
    is_valid_public_key,
    new_card_code,
    parse_code,
    verify_signature,
)

NOW = datetime(2026, 12, 23, 10, 0, tzinfo=UTC)


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def make_key() -> tuple[ec.EllipticCurvePrivateKey, str]:
    key = ec.generate_private_key(ec.SECP256R1())
    raw = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return key, b64url(raw)


def sign_code(key: ec.EllipticCurvePrivateKey, credential: str, at: datetime) -> str:
    """What the member's phone does with Web Crypto: raw r||s signature (B8)."""
    message = f"G1.{credential}.{int(at.timestamp())}"
    r, s = decode_dss_signature(key.sign(message.encode(), ec.ECDSA(hashes.SHA256())))
    return f"{message}.{b64url(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"


def test_a_phone_code_is_read_and_its_signature_checked() -> None:
    key, public = make_key()
    credential = uuid4().hex
    code = parse_code(sign_code(key, credential, NOW))
    assert isinstance(code, QrCode)
    assert code.credential_id.hex == credential
    assert code.made_at == NOW
    assert verify_signature(code, public)


def test_a_changed_code_or_another_key_fails_the_signature() -> None:
    key, public = make_key()
    _, other_public = make_key()
    credential = uuid4().hex
    text = sign_code(key, credential, NOW)
    code = parse_code(text)
    assert isinstance(code, QrCode)
    assert not verify_signature(code, other_public)
    # Moving the time forward to dodge the 60-second limit breaks the signature.
    later = text.replace(str(int(NOW.timestamp())), str(int(NOW.timestamp()) + 120))
    forged = parse_code(later)
    assert isinstance(forged, QrCode)
    assert not verify_signature(forged, public)


def test_a_code_is_accepted_for_sixty_seconds_either_side() -> None:
    # ATT-2: a screenshot taken two minutes earlier is rejected.
    assert is_fresh(NOW, NOW + timedelta(seconds=60), max_age_seconds=60)
    assert not is_fresh(NOW, NOW + timedelta(seconds=61), max_age_seconds=60)
    assert not is_fresh(NOW, NOW + timedelta(minutes=2), max_age_seconds=60)
    # A phone clock running fast is allowed the same margin.
    assert is_fresh(NOW + timedelta(seconds=30), NOW, max_age_seconds=60)
    assert not is_fresh(NOW + timedelta(seconds=90), NOW, max_age_seconds=60)


def test_a_printed_card_is_long_random_and_kept_only_as_a_hash() -> None:
    first, second = new_card_code(), new_card_code()
    assert first != second
    parsed = parse_code(first)
    assert isinstance(parsed, CardCode)
    assert len(card_hash(parsed)) == 64
    assert first not in card_hash(parsed)
    assert card_hash(parsed) == card_hash(CardCode(first))


def test_anything_else_is_not_a_code() -> None:
    for text in ("", "hello", "G1.notahex.123.sig", "G1.abc", "C1.", "C2.abcdefabcdefabcdefabcd", "G1." + "a" * 32):
        assert parse_code(text) is None, text
    bad_signature = f"G1.{uuid4().hex}.{int(NOW.timestamp())}.!!!"
    assert parse_code(bad_signature) is None


def test_only_a_p256_public_key_is_accepted() -> None:
    _, public = make_key()
    assert is_valid_public_key(public)
    assert not is_valid_public_key("not a key")
    assert not is_valid_public_key(b64url(b"\x04" + b"\x00" * 64))
