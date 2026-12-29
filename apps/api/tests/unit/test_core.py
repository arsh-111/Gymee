import pytest

from app.core.ids import new_id
from app.core.logging import redact
from app.core.money import format_rupees
from app.core.settings import Settings


def test_format_rupees_uses_indian_grouping() -> None:
    assert format_rupees(250_000) == "₹2,500"
    assert format_rupees(1_67_00_000) == "₹1,67,000"
    assert format_rupees(250_050) == "₹2,500.50"
    assert format_rupees(0) == "₹0"


def test_new_ids_are_version_7_and_time_ordered() -> None:
    first, second = new_id(), new_id()
    assert first.version == 7
    assert str(first)[:8] <= str(second)[:8]


def test_logs_never_contain_coordinates_mobiles_or_codes() -> None:
    line = 'lat=18.520430 lng=73.856743 mobile +919876543210 {"code": "123456"} Bearer abc.def'
    cleaned = redact(line)
    for secret in ("18.520430", "73.856743", "9876543210", "123456", "abc.def"):
        assert secret not in cleaned


def test_production_refuses_fake_providers() -> None:
    with pytest.raises(ValueError, match="fake providers"):
        Settings(APP_ENV="production", SESSION_SECRET="x" * 40, FIELD_ENCRYPTION_KEY="y" * 40)


def test_production_refuses_sample_secrets() -> None:
    with pytest.raises(ValueError, match="sample secrets"):
        Settings(
            APP_ENV="production",
            STORAGE_PROVIDER="s3",
            MESSAGING_PROVIDER="whatsapp",
            GOOGLE_SIGN_IN_PROVIDER="off",
            PUSH_PROVIDER="off",
            S3_ACCESS_KEY="real",
            S3_SECRET_KEY="real",
        )


def test_production_refuses_online_payments_without_every_gateway_key() -> None:
    real = {
        "APP_ENV": "production",
        "SESSION_SECRET": "s" * 40,
        "FIELD_ENCRYPTION_KEY": "f" * 40,
        "STORAGE_PROVIDER": "s3",
        "S3_ACCESS_KEY": "real-access",
        "S3_SECRET_KEY": "real-secret",
        "MESSAGING_PROVIDER": "whatsapp",
        "PAYMENTS_PROVIDER": "razorpay",
        "FEATURE_ONLINE_PAYMENTS": True,
        "GOOGLE_SIGN_IN_PROVIDER": "off",
        "PUSH_PROVIDER": "off",
    }
    with pytest.raises(ValueError, match="RAZORPAY_WEBHOOK_SECRET, PAYMENTS_GYM_ID"):
        Settings(**real, RAZORPAY_KEY_ID="rzp_live_x", RAZORPAY_KEY_SECRET="k")  # type: ignore[arg-type]
    keys = {"RAZORPAY_KEY_ID": "rzp_live_x", "RAZORPAY_KEY_SECRET": "k", "RAZORPAY_WEBHOOK_SECRET": "w"}
    assert Settings(**real, **keys, PAYMENTS_GYM_ID="g").PAYMENTS_GYM_ID == "g"  # type: ignore[arg-type]


def test_production_refuses_the_fake_google_and_google_without_its_client() -> None:
    real = {
        "APP_ENV": "production",
        "SESSION_SECRET": "s" * 40,
        "FIELD_ENCRYPTION_KEY": "f" * 40,
        "STORAGE_PROVIDER": "s3",
        "S3_ACCESS_KEY": "real-access",
        "S3_SECRET_KEY": "real-secret",
        "MESSAGING_PROVIDER": "whatsapp",
        "PUSH_PROVIDER": "off",
    }
    with pytest.raises(ValueError, match="GOOGLE_SIGN_IN_PROVIDER"):
        Settings(**real, GOOGLE_SIGN_IN_PROVIDER="fake")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET"):
        Settings(**real, GOOGLE_SIGN_IN_PROVIDER="google", GOOGLE_CLIENT_ID="id")  # type: ignore[arg-type]
    ready = Settings(**real, GOOGLE_SIGN_IN_PROVIDER="google", GOOGLE_CLIENT_ID="id", GOOGLE_CLIENT_SECRET="s")  # type: ignore[arg-type]
    assert ready.GOOGLE_SIGN_IN_PROVIDER == "google"


def test_production_refuses_the_fake_notifications_and_firebase_without_its_key() -> None:
    real = {
        "APP_ENV": "production",
        "SESSION_SECRET": "s" * 40,
        "FIELD_ENCRYPTION_KEY": "f" * 40,
        "STORAGE_PROVIDER": "s3",
        "S3_ACCESS_KEY": "real-access",
        "S3_SECRET_KEY": "real-secret",
        "MESSAGING_PROVIDER": "whatsapp",
        "GOOGLE_SIGN_IN_PROVIDER": "off",
    }
    with pytest.raises(ValueError, match="PUSH_PROVIDER"):
        Settings(**real, PUSH_PROVIDER="fake")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="FIREBASE_SERVICE_ACCOUNT"):
        Settings(**real, PUSH_PROVIDER="firebase")  # type: ignore[arg-type]
    ready = Settings(**real, PUSH_PROVIDER="firebase", FIREBASE_SERVICE_ACCOUNT="{}")  # type: ignore[arg-type]
    assert ready.PUSH_PROVIDER == "firebase"
