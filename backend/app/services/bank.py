"""The Bank: identity, numbering and runtime-adjustable policy."""
import secrets
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import BusinessRuleError
from app.repositories.repositories import AccountRepository, SettingRepository

ADJUSTABLE = (
    "DAILY_TRANSFER_LIMIT", "MAX_TRANSACTION_AMOUNT", "EXTERNAL_TRANSFER_FEE",
    "SAVINGS_MIN_BALANCE", "CURRENT_OVERDRAFT_LIMIT", "FD_MIN_AMOUNT", "FD_ANNUAL_RATE",
    "CREDIT_CARD_DEFAULT_LIMIT", "FRAUD_LARGE_AMOUNT", "LOAN_RATE_PERSONAL",
    "LOAN_RATE_HOME", "LOAN_RATE_VEHICLE", "LOAN_RATE_EDUCATION",
)


class Bank:
    def __init__(self, db: Session):
        self.db = db
        self.config = get_settings()
        self.settings_repo = SettingRepository(db)

    @property
    def name(self) -> str:
        return self.config.BANK_NAME

    @property
    def ifsc(self) -> str:
        return self.config.BANK_IFSC

    def policy(self, key: str) -> Decimal:
        if key not in ADJUSTABLE:
            raise KeyError(key)
        override = self.settings_repo.get(key)
        return Decimal(override.value) if override else Decimal(getattr(self.config, key))

    def all_policies(self) -> dict[str, Decimal]:
        return {key: self.policy(key) for key in ADJUSTABLE}

    def set_policy(self, key: str, value: str, admin_id: int) -> None:
        from app.models import SystemSetting
        if key not in ADJUSTABLE:
            raise BusinessRuleError(f"Unknown setting {key}")
        try:
            number = Decimal(value)
        except InvalidOperation as exc:
            raise BusinessRuleError("Value must be a number") from exc
        if not number.is_finite() or number < 0 or number > Decimal("1000000000"):
            raise BusinessRuleError("Value out of range")
        row = self.settings_repo.get(key)
        if row:
            row.value, row.updated_by = str(number), admin_id
        else:
            self.settings_repo.add(SystemSetting(key=key, value=str(number), updated_by=admin_id))

    # -- numbering ---------------------------------------------------------
    def new_account_number(self) -> str:
        repo = AccountRepository(self.db)
        while True:
            number = str(secrets.randbelow(9 * 10**11) + 10**11)
            if repo.by_number(number) is None:
                return number

    @staticmethod
    def new_reference() -> str:
        return "TXN" + secrets.token_hex(10).upper()

    @staticmethod
    def new_card_number() -> str:
        """Luhn-valid number in a private test range (not a real card network BIN)."""
        digits = [9, 9] + [secrets.randbelow(10) for _ in range(13)]
        total = 0
        for index, digit in enumerate(reversed(digits)):
            value = digit * 2 if index % 2 == 0 else digit
            total += value - 9 if value > 9 else value
        digits.append((10 - total % 10) % 10)
        return "".join(map(str, digits))

    # -- calendar ----------------------------------------------------------
    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.config.TIMEZONE)

    def today(self) -> date:
        return datetime.now(self.tz).date()

    def day_bounds(self, start: date, end: date) -> tuple[datetime, datetime]:
        """[start 00:00, end+1 00:00) in the bank's timezone, as UTC."""
        lower = datetime.combine(start, time.min, self.tz)
        upper = datetime.combine(end + timedelta(days=1), time.min, self.tz)
        return lower.astimezone(timezone.utc), upper.astimezone(timezone.utc)
