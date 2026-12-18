"""All runtime configuration. Every value comes from the environment / .env file."""
from decimal import Decimal
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Application
    APP_NAME: str
    ENVIRONMENT: str
    API_PREFIX: str
    CORS_ORIGINS: str
    ENABLE_DOCS: bool
    TRUST_PROXY_HEADERS: bool
    TIMEZONE: str
    CURRENCY: str
    BANK_NAME: str
    BANK_IFSC: str

    # Data stores
    DATABASE_URL: str
    REDIS_URL: str
    DB_POOL_SIZE: int
    DB_MAX_OVERFLOW: int

    # Security
    JWT_SECRET: str
    JWT_ALGORITHM: str
    ACCESS_TOKEN_MINUTES: int
    REFRESH_TOKEN_DAYS: int
    CSRF_SECRET: str
    FIELD_ENCRYPTION_KEYS: str  # comma separated Fernet keys, newest first
    COOKIE_SECURE: bool
    BCRYPT_ROUNDS: int
    MAX_FAILED_LOGINS: int
    LOCKOUT_MINUTES: int
    OTP_TTL_SECONDS: int
    OTP_MAX_ATTEMPTS: int
    OTP_LENGTH: int
    OTP_MAX_SENDS_PER_HOUR: int

    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int
    AUTH_RATE_LIMIT_PER_MINUTE: int

    # Uploads
    UPLOAD_DIR: str
    MAX_UPLOAD_BYTES: int

    # Notifications
    TASKS_EAGER: bool
    QUEUE_NAME: str
    EMAIL_BACKEND: str  # console | smtp
    SMTP_HOST: str
    SMTP_PORT: int
    SMTP_USERNAME: str
    SMTP_PASSWORD: str
    SMTP_FROM: str
    SMTP_STARTTLS: bool
    SMS_BACKEND: str  # console | http
    SMS_API_URL: str
    SMS_API_KEY: str
    SCHEDULER_INTERVAL_SECONDS: int

    # Banking policy (defaults; admin may override at runtime)
    ALLOW_SELF_SERVICE_DEPOSIT: bool
    SIMULATE_EXTERNAL_RAIL: bool
    DAILY_TRANSFER_LIMIT: Decimal
    MAX_TRANSACTION_AMOUNT: Decimal
    EXTERNAL_TRANSFER_FEE: Decimal
    SAVINGS_MIN_BALANCE: Decimal
    CURRENT_OVERDRAFT_LIMIT: Decimal
    FD_MIN_AMOUNT: Decimal
    FD_ANNUAL_RATE: Decimal
    CREDIT_CARD_DEFAULT_LIMIT: Decimal
    FRAUD_LARGE_AMOUNT: Decimal
    FRAUD_VELOCITY_COUNT: int
    FRAUD_VELOCITY_MINUTES: int
    LOAN_RATE_PERSONAL: Decimal
    LOAN_RATE_HOME: Decimal
    LOAN_RATE_VEHICLE: Decimal
    LOAN_RATE_EDUCATION: Decimal

    # First admin (used only by the seed command)
    ADMIN_EMAIL: str
    ADMIN_PASSWORD: str

    @model_validator(mode="after")
    def refuse_unsafe_settings(self):
        for name in ("JWT_SECRET", "CSRF_SECRET", "FIELD_ENCRYPTION_KEYS"):
            value = getattr(self, name)
            if "CHANGE_ME" in value or len(value) < 32:
                raise ValueError(f"{name} must be a strong random value")
        if self.ENVIRONMENT == "production":
            unsafe = {
                "COOKIE_SECURE must be true": not self.COOKIE_SECURE,
                "ALLOW_SELF_SERVICE_DEPOSIT must be false": self.ALLOW_SELF_SERVICE_DEPOSIT,
                "SIMULATE_EXTERNAL_RAIL must be false": self.SIMULATE_EXTERNAL_RAIL,
                "EMAIL_BACKEND must be smtp (console logs one-time codes)":
                    self.EMAIL_BACKEND != "smtp",
                "SMS_BACKEND must be http (console logs messages)": self.SMS_BACKEND != "http",
            }
            if problems := [message for message, bad in unsafe.items() if bad]:
                raise ValueError("Unsafe production settings: " + "; ".join(problems))
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
