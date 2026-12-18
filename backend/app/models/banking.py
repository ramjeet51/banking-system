from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import MONEY, Base, TimestampMixin, enum_type
from app.models.enums import (BeneficiaryStatus, Frequency, ScheduleStatus, TxnStatus, TxnType)


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("debit_account_id IS NOT NULL OR credit_account_id IS NOT NULL "
                        "OR card_id IS NOT NULL", name="has_party"),
        UniqueConstraint("initiated_by", "idempotency_key"),
        Index("ix_transactions_debit_created", "debit_account_id", "created_at"),
        Index("ix_transactions_credit_created", "credit_account_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(32), unique=True)
    type: Mapped[TxnType] = mapped_column(enum_type(TxnType), index=True)
    status: Mapped[TxnStatus] = mapped_column(enum_type(TxnStatus), index=True)
    amount: Mapped[Decimal] = mapped_column(MONEY)
    revenue_amount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    debit_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"))
    credit_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"))
    debit_balance_after: Mapped[Decimal | None] = mapped_column(MONEY)
    credit_balance_after: Mapped[Decimal | None] = mapped_column(MONEY)
    external_account: Mapped[str | None] = mapped_column(String(34))
    external_ifsc: Mapped[str | None] = mapped_column(String(11))
    external_name: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(200), default="")
    card_id: Mapped[int | None] = mapped_column(ForeignKey("cards.id"), index=True)
    loan_id: Mapped[int | None] = mapped_column(ForeignKey("loans.id"), index=True)
    initiated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    idempotency_key: Mapped[str | None] = mapped_column(String(64))
    failure_reason: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Beneficiary(TimestampMixin, Base):
    __tablename__ = "beneficiaries"
    __table_args__ = (UniqueConstraint("customer_id", "account_number", "ifsc"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    nickname: Mapped[str] = mapped_column(String(60))
    holder_name: Mapped[str] = mapped_column(String(120))
    account_number: Mapped[str] = mapped_column(String(34))
    ifsc: Mapped[str] = mapped_column(String(11))
    bank_name: Mapped[str] = mapped_column(String(120))
    status: Mapped[BeneficiaryStatus] = mapped_column(
        enum_type(BeneficiaryStatus), default=BeneficiaryStatus.PENDING, index=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    customer = relationship("Customer")


class ScheduledTransfer(TimestampMixin, Base):
    __tablename__ = "scheduled_transfers"
    __table_args__ = (CheckConstraint("amount > 0", name="amount_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    source_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    beneficiary_id: Mapped[int] = mapped_column(ForeignKey("beneficiaries.id", ondelete="CASCADE"))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    description: Mapped[str] = mapped_column(String(200), default="")
    frequency: Mapped[Frequency] = mapped_column(enum_type(Frequency))
    next_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    remaining_runs: Mapped[int] = mapped_column()
    status: Mapped[ScheduleStatus] = mapped_column(
        enum_type(ScheduleStatus), default=ScheduleStatus.ACTIVE, index=True)
    last_error: Mapped[str | None] = mapped_column(String(200))
