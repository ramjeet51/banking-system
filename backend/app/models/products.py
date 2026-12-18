"""Loans and cards, each a single-table inheritance hierarchy."""
from abc import abstractmethod
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import ClassVar

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.exceptions import BusinessRuleError, InsufficientFunds
from app.database.base import MONEY, RATE, ZERO, Base, TimestampMixin, enum_type
from app.models.enums import CardStatus, CardType, LoanStatus, LoanType

CENT = Decimal("0.01")


def calculate_emi(principal: Decimal, annual_rate: Decimal, months: int) -> Decimal:
    r = annual_rate / Decimal(1200)
    if r == 0:
        return (principal / months).quantize(CENT, ROUND_HALF_UP)
    factor = (1 + r) ** months
    return (principal * r * factor / (factor - 1)).quantize(CENT, ROUND_HALF_UP)


class Loan(TimestampMixin, Base):
    __tablename__ = "loans"
    __table_args__ = (
        CheckConstraint("principal > 0", name="principal_positive"),
        CheckConstraint("outstanding >= 0", name="outstanding_positive"),
        CheckConstraint("tenure_months > 0", name="tenure_positive"),
    )
    __mapper_args__ = {"polymorphic_on": "loan_type", "polymorphic_abstract": True}

    max_principal: ClassVar[Decimal]
    max_tenure_months: ClassVar[int]
    rate_setting: ClassVar[str]

    id: Mapped[int] = mapped_column(primary_key=True)
    loan_type: Mapped[LoanType] = mapped_column(enum_type(LoanType))
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    principal: Mapped[Decimal] = mapped_column(MONEY)
    annual_rate: Mapped[Decimal] = mapped_column(RATE)
    tenure_months: Mapped[int] = mapped_column()
    emi: Mapped[Decimal] = mapped_column(MONEY)
    outstanding: Mapped[Decimal] = mapped_column(MONEY, default=ZERO)
    paid_installments: Mapped[int] = mapped_column(default=0)
    purpose: Mapped[str] = mapped_column(String(300))
    monthly_income_enc: Mapped[str] = mapped_column(Text)
    status: Mapped[LoanStatus] = mapped_column(
        enum_type(LoanStatus), default=LoanStatus.SUBMITTED, index=True)
    review_note: Mapped[str | None] = mapped_column(String(300))
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    disbursed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    customer = relationship("Customer", foreign_keys=[customer_id])

    @abstractmethod
    def required_documents(self) -> list[str]: ...

    def validate_request(self) -> None:
        if self.principal > self.max_principal:
            raise BusinessRuleError(f"Maximum amount for this loan is {self.max_principal}")
        if self.tenure_months > self.max_tenure_months:
            raise BusinessRuleError(f"Maximum tenure is {self.max_tenure_months} months")

    def next_payment(self) -> tuple[Decimal, Decimal]:
        """(principal part, interest part) of the next instalment."""
        interest = (self.outstanding * self.annual_rate / Decimal(1200)).quantize(CENT, ROUND_HALF_UP)
        is_last = self.paid_installments + 1 >= self.tenure_months
        principal = self.outstanding if is_last else min(self.emi - interest, self.outstanding)
        return principal, interest

    def schedule(self) -> list[dict]:
        balance, rows = self.principal, []
        for n in range(1, self.tenure_months + 1):
            interest = (balance * self.annual_rate / Decimal(1200)).quantize(CENT, ROUND_HALF_UP)
            principal = balance if n == self.tenure_months else min(self.emi - interest, balance)
            balance -= principal
            rows.append({"installment": n, "principal": principal, "interest": interest,
                         "payment": principal + interest, "balance": balance})
            if balance == 0:
                break
        return rows


class PersonalLoan(Loan):
    __mapper_args__ = {"polymorphic_identity": LoanType.PERSONAL}
    max_principal, max_tenure_months = Decimal("2500000"), 60
    rate_setting = "LOAN_RATE_PERSONAL"

    def required_documents(self) -> list[str]:
        return ["identity", "income_proof"]


class HomeLoan(Loan):
    __mapper_args__ = {"polymorphic_identity": LoanType.HOME}
    max_principal, max_tenure_months = Decimal("50000000"), 360
    rate_setting = "LOAN_RATE_HOME"

    def required_documents(self) -> list[str]:
        return ["identity", "income_proof", "property_papers"]


class VehicleLoan(Loan):
    __mapper_args__ = {"polymorphic_identity": LoanType.VEHICLE}
    max_principal, max_tenure_months = Decimal("5000000"), 84
    rate_setting = "LOAN_RATE_VEHICLE"

    def required_documents(self) -> list[str]:
        return ["identity", "income_proof", "vehicle_quotation"]


class EducationLoan(Loan):
    __mapper_args__ = {"polymorphic_identity": LoanType.EDUCATION}
    max_principal, max_tenure_months = Decimal("7500000"), 180
    rate_setting = "LOAN_RATE_EDUCATION"

    def required_documents(self) -> list[str]:
        return ["identity", "admission_letter"]


class Card(TimestampMixin, Base):
    """Only the last four digits are readable; the number is encrypted and CVV is never stored."""

    __tablename__ = "cards"
    __table_args__ = (CheckConstraint("outstanding >= 0", name="outstanding_positive"),)
    __mapper_args__ = {"polymorphic_on": "card_type", "polymorphic_abstract": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    card_type: Mapped[CardType] = mapped_column(enum_type(CardType))
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    pan_enc: Mapped[str] = mapped_column(Text)
    last4: Mapped[str] = mapped_column(String(4))
    expiry: Mapped[date] = mapped_column(Date)
    status: Mapped[CardStatus] = mapped_column(
        enum_type(CardStatus), default=CardStatus.PENDING, index=True)
    block_reason: Mapped[str | None] = mapped_column(String(200))
    blocked_by_bank: Mapped[bool] = mapped_column(default=False)
    credit_limit: Mapped[Decimal] = mapped_column(MONEY, default=ZERO)
    outstanding: Mapped[Decimal] = mapped_column(MONEY, default=ZERO)

    account = relationship("Account")
    customer = relationship("Customer")

    def ensure_usable(self, today: date) -> None:
        if self.status != CardStatus.ACTIVE:
            raise BusinessRuleError(f"Card is {self.status.value}")
        if self.expiry < today:
            raise BusinessRuleError("Card has expired")

    @abstractmethod
    def available(self) -> Decimal: ...


class DebitCard(Card):
    __mapper_args__ = {"polymorphic_identity": CardType.DEBIT}

    def available(self) -> Decimal:
        return self.account.available_balance


class CreditCard(Card):
    __mapper_args__ = {"polymorphic_identity": CardType.CREDIT}

    def available(self) -> Decimal:
        return self.credit_limit - self.outstanding

    def charge(self, amount: Decimal) -> None:
        if amount > self.available():
            raise InsufficientFunds("Credit limit exceeded")
        self.outstanding += amount

    def repay(self, amount: Decimal) -> None:
        if amount > self.outstanding:
            raise BusinessRuleError("Payment exceeds the outstanding amount")
        self.outstanding -= amount
