from abc import abstractmethod
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.exceptions import BusinessRuleError, InsufficientFunds
from app.database.base import MONEY, RATE, ZERO, Base, TimestampMixin, enum_type
from app.models.enums import AccountStatus, AccountType


class Account(TimestampMixin, Base):
    """Abstract account. The balance is encapsulated: change it only via credit()/debit()."""

    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint("balance >= -overdraft_limit", name="balance_floor"),
        CheckConstraint("overdraft_limit >= 0", name="overdraft_positive"),
    )
    __mapper_args__ = {"polymorphic_on": "account_type", "polymorphic_abstract": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    account_number: Mapped[str] = mapped_column(String(20), unique=True)
    account_type: Mapped[AccountType] = mapped_column(enum_type(AccountType))
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[AccountStatus] = mapped_column(
        enum_type(AccountStatus), default=AccountStatus.PENDING, index=True)
    _balance: Mapped[Decimal] = mapped_column("balance", MONEY, default=ZERO)
    overdraft_limit: Mapped[Decimal] = mapped_column(MONEY, default=ZERO)
    minimum_balance: Mapped[Decimal] = mapped_column(MONEY, default=ZERO)

    customer = relationship("Customer")

    @property
    def balance(self) -> Decimal:
        return self._balance if self._balance is not None else ZERO

    @property
    def available_balance(self) -> Decimal:
        return max(ZERO, self.spendable())

    @abstractmethod
    def spendable(self) -> Decimal:
        """How much may leave the account right now (polymorphic per account type)."""

    def ensure_can_receive(self) -> None:
        if self.status not in (AccountStatus.ACTIVE, AccountStatus.FROZEN):
            raise BusinessRuleError(f"Account {self.account_number} cannot receive money")

    def ensure_can_debit(self) -> None:
        if self.status != AccountStatus.ACTIVE:
            raise BusinessRuleError(f"Account {self.account_number} is {self.status.value}")

    def credit(self, amount: Decimal) -> Decimal:
        self._require_positive(amount)
        self.ensure_can_receive()
        self._balance = self.balance + amount
        return self._balance

    def debit(self, amount: Decimal) -> Decimal:
        self._require_positive(amount)
        self.ensure_can_debit()
        if amount > self.spendable():
            raise InsufficientFunds("Insufficient available balance")
        self._balance = self.balance - amount
        return self._balance

    @staticmethod
    def _require_positive(amount: Decimal) -> None:
        if amount <= 0:
            raise BusinessRuleError("Amount must be greater than zero")


class SavingsAccount(Account):
    __mapper_args__ = {"polymorphic_identity": AccountType.SAVINGS}

    def spendable(self) -> Decimal:
        return self.balance - (self.minimum_balance or ZERO)


class CurrentAccount(Account):
    __mapper_args__ = {"polymorphic_identity": AccountType.CURRENT}

    def spendable(self) -> Decimal:
        return self.balance + (self.overdraft_limit or ZERO)


class FixedDepositAccount(Account):
    __mapper_args__ = {"polymorphic_identity": AccountType.FIXED_DEPOSIT}

    term_months: Mapped[int | None] = mapped_column()
    interest_rate: Mapped[Decimal | None] = mapped_column(RATE)
    maturity_date: Mapped[date | None] = mapped_column(Date, index=True)
    interest_paid: Mapped[bool | None] = mapped_column(default=False)
    funding_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"))

    def spendable(self) -> Decimal:
        return ZERO  # funds leave only through closure

    def maturity_interest(self) -> Decimal:
        interest = self.balance * self.interest_rate / 100 * self.term_months / 12
        return interest.quantize(Decimal("0.01"))

    def release(self) -> Decimal:
        """Empty the deposit at closure and return the released amount."""
        self.ensure_can_debit()
        amount, self._balance = self.balance, ZERO
        return amount
