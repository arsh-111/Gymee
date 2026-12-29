"""Settings read from the environment (B12). Checked once at start-up."""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Values shipped in .env.example. Production must never run with them (B12).
SAMPLE_SECRETS = frozenset(
    {
        "change-me-session-secret-at-least-32-characters",
        "change-me-field-encryption-key-32-chars-min",
        "sample-access-key",
        "sample-secret-key",
    }
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../../.env"), extra="ignore")

    APP_ENV: Literal["development", "test", "production"] = "development"
    APP_NAME: str = "jymee"
    APP_BASE_URL: str = "http://localhost:3000"
    API_BASE_URL: str = "http://localhost:8000"

    DATABASE_URL: str = "postgresql+psycopg://gymee_app:gymee_app@localhost:5433/gymee"
    DATABASE_MIGRATION_URL: str = "postgresql+psycopg://gymee_owner:gymee_owner@localhost:5433/gymee"

    # Sample defaults below are refused in production by refuse_unsafe_production.
    SESSION_SECRET: str = "change-me-session-secret-at-least-32-characters"  # noqa: S105
    FIELD_ENCRYPTION_KEY: str = "change-me-field-encryption-key-32-chars-min"

    STORAGE_PROVIDER: Literal["fake", "s3"] = "fake"
    STORAGE_LOCAL_DIR: str = "var/storage"
    S3_ENDPOINT: str = ""
    S3_BUCKET: str = ""
    S3_ACCESS_KEY: str = "sample-access-key"
    S3_SECRET_KEY: str = "sample-secret-key"  # noqa: S105

    # Billing limits (rule 5: limits are settings, never numbers in the code).
    GST_RATE_PERCENT: int = 18
    FREEZE_MAX_DAYS: int = 90
    RECEIPT_LINK_DAYS: int = 30

    # Reminders (MSG-2, MSG-4), in the gym's own time zone. 20 means up to 7:59 pm.
    OVERDUE_REMINDER_DAYS: int = 3
    MESSAGE_SEND_FROM_HOUR: int = 9
    MESSAGE_SEND_UNTIL_HOUR: int = 20

    # Attendance (ATT-3, ATT-17).
    VISIT_MERGE_HOURS: int = 4
    LOCATION_MAX_ACCURACY_M: int = 100
    # Time in the gym (proposed ATT-21): a later scan in the same visit counts as leaving
    # only this long after arriving, so a double scan at the door is not a 1-minute visit.
    CHECKOUT_MIN_MINUTES: int = 10

    # Entrance codes and devices (ATT-2, B8). A phone makes a new code every 30 seconds;
    # a code is accepted for 60 seconds either side of the scan.
    QR_CODE_REFRESH_SECONDS: int = 30
    QR_CODE_MAX_AGE_SECONDS: int = 60
    # Home screens (DSH-2, DSH-3, APP-3). A paying member with no visit for this many
    # days is on the owner's call list; busy times look back this many weeks; a streak
    # week needs this many visits.
    NOT_VISITED_DAYS: int = 10
    BUSY_TIMES_WEEKS: int = 8
    STREAK_WEEK_MIN_VISITS: int = 3
    # Owner analytics (proposed DSH-6 to DSH-9): Part A's renewal window (DSH-4), how many
    # months of revenue to show, and how many people in each top list.
    RENEWAL_GRACE_DAYS: int = 15
    ANALYTICS_REVENUE_MONTHS: int = 6
    ANALYTICS_TOP_PEOPLE: int = 10
    # A device clock off by more than this is shown to the owner (B8 "Watch it").
    DEVICE_CLOCK_WARN_SECONDS: int = 120
    # NFR-9 and Part A "Watch it": when the team hears about an entrance device.
    DEVICE_SILENT_ALERT_MINUTES: int = 30
    DEVICE_WAITING_ALERT_HOURS: int = 24

    # Joining a gym (USR-4, USR-6)
    JOIN_REQUEST_DAYS: int = 7
    JOIN_CODE_MAX_TRIES: int = 5
    JOIN_CODE_WAIT_MINUTES: int = 15

    # Personal training (USR-10 to USR-13). Weeks run Monday to Sunday in this timezone,
    # since a personal account belongs to no gym.
    PERSONAL_TIMEZONE: str = "Asia/Kolkata"
    # Trainer assignments (TRN-12, APP-5): how many weeks back done and missed items show.
    ASSIGNMENT_HISTORY_WEEKS: int = 4
    # TRN-3: days before a trainer may ask the same member again after a "no", a stop or a
    # withdrawn request, so a member is not sent the same WhatsApp request over and over.
    TRAINER_REQUEST_COOLDOWN_DAYS: int = 7
    # Part A step 5: the small increase suggested after every set of an exercise hits its target.
    TRAINING_WEIGHT_STEP_G: int = 2500
    TRAINING_REPS_STEP: int = 2
    TRAINING_SECONDS_STEP: int = 5
    # Part A step 5: this many missed sessions in the last 7 days suggests an easier week.
    TRAINING_MISSED_FOR_EASIER_WEEK: int = 2

    # ATT-19: the most corners a gym's outline may have. Three is the fewest that enclose an
    # area. Past about a dozen, extra corners move the edge by less than a phone's own GPS
    # error (about 5 m at best outdoors, 95% of readings), so they add nothing but work.
    GYM_OUTLINE_MAX_POINTS: int = 12
    # ATT-19: every corner within this many metres of the outline's middle; a wider shape
    # is a mistake (a corner taken far from the gym), not a building.
    GYM_OUTLINE_MAX_SPAN_M: int = 500

    MESSAGING_PROVIDER: Literal["fake", "whatsapp"] = "fake"
    DEV_INBOX_PATH: str = "var/dev-inbox.jsonl"
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_WEBHOOK_SECRET: str = ""

    SMS_PROVIDER: Literal["fake", "msg91"] = "fake"
    SMS_API_KEY: str = ""
    SMS_SENDER_ID: str = ""

    # MSG-8 (proposed): notifications on the phone app, beside the WhatsApp messages. fake
    # writes them to DEV_INBOX_PATH; firebase needs the JSON key of a service account in the
    # Firebase project the app was built with.
    PUSH_PROVIDER: Literal["off", "fake", "firebase"] = "off"
    FIREBASE_SERVICE_ACCOUNT: str = ""

    # AUTH-7: "Continue with Google". off hides it; fake is a development consent page at
    # /dev/google; google uses Google's OAuth client (Google Cloud console). Google must
    # list APP_BASE_URL + /api/v1/auth/google/callback as an authorised redirect address.
    GOOGLE_SIGN_IN_PROVIDER: Literal["off", "fake", "google"] = "off"
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""

    PAYMENTS_PROVIDER: Literal["fake", "razorpay"] = "fake"
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""
    # The gym whose Razorpay account the keys belong to. Online payments are offered only
    # there, so nobody pays into another gym's account (Part A: money goes straight to
    # whoever earned it). Each gym needs its own account before a second gym uses them.
    PAYMENTS_GYM_ID: str = ""
    # Razorpay needs an email for each customer, and members are not asked for one.
    PAYMENTS_CUSTOMER_EMAIL: str = "void@razorpay.com"
    DEV_GATEWAY_PATH: str = "var/dev-gateway.jsonl"
    # PAY-6: how long a payment link stays open.
    PAYMENT_LINK_HOURS: int = 72
    # PAY-7: ask for an AutoPay debit this many days before the period ends. The member's
    # bank notifies them and the debit follows about a day later (Part A, UPI AutoPay).
    AUTOPAY_DEBIT_DAYS_BEFORE: int = 3
    # MSG-6: a WhatsApp failure reported later than this after sending gets no SMS.
    SMS_FALLBACK_HOURS: int = 24
    # MSG-6: the DLT template id registered for each message template sent by SMS.
    SMS_TEMPLATE_IDS: dict[str, str] = {}

    FEATURE_ONLINE_PAYMENTS: bool = False
    FEATURE_AUTOPAY: bool = False
    FEATURE_SMS_FALLBACK: bool = False
    FEATURE_TRAINER_FEES: bool = False
    FEATURE_DIET_PLANS: bool = False
    FEATURE_RFID: bool = False

    # The youngest age that can have an account. US law (COPPA) asks for much more below 13;
    # between this and 18, a parent agrees first (Part A "Privacy").
    MIN_ACCOUNT_AGE: int = 13
    # Codes, request limits, finished jobs and ended sign-ins: India's DPDP Rules (r. 6 and 8)
    # ask to keep such records for at least one year, and to delete them after that.
    SECURITY_RECORD_DAYS: int = 365

    # Request limits on sign-in codes (B11): per number in 15 minutes, per address per hour.
    # The first also limits links to one parent in a day.
    CODE_REQUESTS_PER_NUMBER: int = 5
    CODE_REQUESTS_PER_ADDRESS: int = 60
    # Password tries (B11): per number in 15 minutes, and per address per hour against
    # one machine trying many numbers.
    PASSWORD_TRIES_PER_NUMBER: int = 10
    PASSWORD_TRIES_PER_ADDRESS: int = 100
    # Proxies in front of the web app that add the caller's address to X-Forwarded-For:
    # 1 for the load balancer (or for the web app itself, in development), 2 with a CDN too.
    FORWARDED_FOR_HOPS: int = 1

    ERROR_TRACKING_DSN: str = ""
    LOG_LEVEL: str = "INFO"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @model_validator(mode="after")
    def refuse_unsafe_production(self) -> "Settings":
        if len(self.SESSION_SECRET) < 32:
            raise ValueError("SESSION_SECRET must be at least 32 characters")
        if not self.is_production:
            return self
        fakes = [
            name
            for name in (
                "STORAGE_PROVIDER",
                "MESSAGING_PROVIDER",
                "SMS_PROVIDER",
                "PAYMENTS_PROVIDER",
            )
            if getattr(self, name) == "fake"
        ]
        # SMS and payments are Release 2: fake is acceptable while their flags are off.
        if not self.FEATURE_SMS_FALLBACK and "SMS_PROVIDER" in fakes:
            fakes.remove("SMS_PROVIDER")
        if not (self.FEATURE_ONLINE_PAYMENTS or self.FEATURE_AUTOPAY) and "PAYMENTS_PROVIDER" in fakes:
            fakes.remove("PAYMENTS_PROVIDER")
        # Both may also be off.
        fakes += [name for name in ("GOOGLE_SIGN_IN_PROVIDER", "PUSH_PROVIDER") if getattr(self, name) == "fake"]
        if fakes:
            raise ValueError(f"Production cannot use fake providers: {', '.join(fakes)}")
        if self.GOOGLE_SIGN_IN_PROVIDER == "google" and not (self.GOOGLE_CLIENT_ID and self.GOOGLE_CLIENT_SECRET):
            raise ValueError("Google sign-in needs GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET")
        if self.PUSH_PROVIDER == "firebase" and not self.FIREBASE_SERVICE_ACCOUNT:
            raise ValueError("Phone notifications need FIREBASE_SERVICE_ACCOUNT")
        if self.PAYMENTS_PROVIDER == "razorpay" and (self.FEATURE_ONLINE_PAYMENTS or self.FEATURE_AUTOPAY):
            needed = ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET", "PAYMENTS_GYM_ID")
            missing = [name for name in needed if not getattr(self, name)]
            if missing:
                raise ValueError(f"Online payments need {', '.join(missing)}")
        secrets = {
            self.SESSION_SECRET,
            self.FIELD_ENCRYPTION_KEY,
            self.S3_ACCESS_KEY,
            self.S3_SECRET_KEY,
        }
        if secrets & SAMPLE_SECRETS:
            raise ValueError("Production cannot use sample secrets from .env.example")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
