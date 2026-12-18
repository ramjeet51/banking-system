import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import (AfterValidator, AwareDatetime, BaseModel, ConfigDict, EmailStr, Field,
                      StringConstraints)

from app.models.enums import (AccountStatus, AccountType, AlertSeverity, BeneficiaryStatus,
                              CardStatus, CardType, Frequency, KycStatus, LoanStatus, LoanType,
                              NotificationCategory, Role, ScheduleStatus, TicketStatus, TxnStatus,
                              TxnType)


def _strong_password(value: str) -> str:
    if len(value.encode()) > 72:
        raise ValueError("Password is too long")
    if not (re.search(r"[a-z]", value) and re.search(r"[A-Z]", value) and re.search(r"\d", value)):
        raise ValueError("Use upper and lower case letters and a number")
    return value


Password = Annotated[str, Field(min_length=10), AfterValidator(_strong_password)]
Money = Annotated[Decimal, Field(gt=0, max_digits=15, decimal_places=2)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Phone = Annotated[str, StringConstraints(pattern=r"^\+?\d{10,15}$")]
Code = Annotated[str, StringConstraints(pattern=r"^\d{4,8}$")]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Ifsc = Annotated[str, StringConstraints(to_upper=True, pattern=r"^[A-Za-z]{4}0[A-Za-z0-9]{6}$")]


class Orm(BaseModel):
    model_config = ConfigDict(from_attributes=True)


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    size: int


class Message(BaseModel):
    message: str


# -- auth ----------------------------------------------------------------------
class RegisterIn(BaseModel):
    full_name: Name
    email: EmailStr
    phone: Phone
    password: Password


class EmailIn(BaseModel):
    email: EmailStr


class VerifyIn(EmailIn):
    code: Code


class LoginIn(EmailIn):
    password: str = Field(max_length=200)


class MfaIn(BaseModel):
    mfa_token: str
    code: Code


class ResetIn(VerifyIn):
    new_password: Password


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: Password


class CodeIn(BaseModel):
    code: Code


class UserOut(Orm):
    id: int
    role: Role
    email: str
    phone: str
    full_name: str
    is_active: bool
    totp_enabled: bool
    created_at: datetime


class ProfileOut(UserOut):
    dob: date | None = None
    address: str | None = None
    kyc_status: KycStatus | None = None
    kyc_note: str | None = None
    national_id_last4: str | None = None


class TokenOut(BaseModel):
    access_token: str | None = None
    mfa_required: bool = False
    mfa_token: str | None = None
    user: ProfileOut | None = None


class SessionOut(Orm):
    id: str
    user_agent: str
    ip_address: str
    created_at: datetime
    current: bool = False


class ProfileIn(BaseModel):
    full_name: Name
    phone: Phone
    address: Note | None = None


class KycIn(BaseModel):
    dob: date
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=300)]
    national_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9]{6,20}$")]


class DocumentOut(Orm):
    id: int
    kind: str
    filename: str
    loan_id: int | None
    created_at: datetime


# -- banking -------------------------------------------------------------------
class AccountOut(Orm):
    id: int
    account_number: str
    account_type: AccountType
    status: AccountStatus
    balance: Decimal
    available_balance: Decimal
    customer_id: int
    created_at: datetime
    maturity_date: date | None = None
    interest_rate: Decimal | None = None
    term_months: int | None = None


class AccountIn(BaseModel):
    account_type: Literal[AccountType.SAVINGS, AccountType.CURRENT]


class FixedDepositIn(BaseModel):
    source_account_id: int
    amount: Money
    term_months: int = Field(ge=3, le=120)


class AmountIn(BaseModel):
    account_id: int
    amount: Money


class TransferIn(BaseModel):
    source_account_id: int
    amount: Money
    beneficiary_id: int | None = None
    destination_account_id: int | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""


class ScheduleIn(BaseModel):
    source_account_id: int
    beneficiary_id: int
    amount: Money
    frequency: Frequency
    start_at: AwareDatetime
    runs: int = Field(default=1, ge=1, le=120)
    description: Annotated[str, StringConstraints(max_length=200)] = ""


class ScheduleOut(Orm):
    id: int
    beneficiary_id: int
    source_account_id: int
    amount: Decimal
    frequency: Frequency
    next_run_at: datetime
    remaining_runs: int
    status: ScheduleStatus
    last_error: str | None


class TransactionOut(Orm):
    id: int
    reference: str
    type: TxnType
    status: TxnStatus
    amount: Decimal
    debit_account_id: int | None
    credit_account_id: int | None
    description: str
    external_name: str | None
    failure_reason: str | None
    created_at: datetime


class BeneficiaryIn(BaseModel):
    nickname: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    holder_name: Name
    account_number: Annotated[str, StringConstraints(pattern=r"^\d{8,18}$")]
    ifsc: Ifsc
    bank_name: Name


class BeneficiaryOut(Orm):
    id: int
    customer_id: int
    nickname: str
    holder_name: str
    account_number: str
    ifsc: str
    bank_name: str
    status: BeneficiaryStatus


class LoanQuoteIn(BaseModel):
    loan_type: LoanType
    principal: Money
    tenure_months: int = Field(ge=3, le=360)


class LoanQuoteOut(BaseModel):
    annual_rate: Decimal
    emi: Decimal
    total_payment: Decimal
    total_interest: Decimal


class LoanIn(LoanQuoteIn):
    account_id: int
    purpose: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]
    monthly_income: Money


class LoanOut(Orm):
    id: int
    loan_type: LoanType
    customer_id: int
    principal: Decimal
    annual_rate: Decimal
    tenure_months: int
    emi: Decimal
    outstanding: Decimal
    paid_installments: int
    purpose: str
    status: LoanStatus
    review_note: str | None
    created_at: datetime


class InstallmentOut(BaseModel):
    installment: int
    principal: Decimal
    interest: Decimal
    payment: Decimal
    balance: Decimal


class PayEmiIn(BaseModel):
    account_id: int


class CardIn(BaseModel):
    card_type: CardType
    account_id: int


class CardOut(Orm):
    id: int
    customer_id: int
    card_type: CardType
    last4: str
    expiry: date
    status: CardStatus
    block_reason: str | None
    credit_limit: Decimal
    outstanding: Decimal


class BlockIn(BaseModel):
    reason: Note = ""


class PurchaseIn(BaseModel):
    amount: Money
    merchant: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]


class NotificationOut(Orm):
    id: int
    category: NotificationCategory
    title: str
    message: str
    is_read: bool
    created_at: datetime


class TicketIn(BaseModel):
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=150)]
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10,
                                              max_length=2000)]


class ContactIn(TicketIn):
    email: EmailStr


class TicketOut(Orm):
    id: int
    customer_id: int | None
    contact_email: str
    subject: str
    message: str
    reply: str | None
    status: TicketStatus
    created_at: datetime


class TicketReplyIn(BaseModel):
    reply: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=2000)]
    status: TicketStatus = TicketStatus.RESOLVED


class DecisionIn(BaseModel):
    approve: bool
    note: Note = ""


class EmployeeIn(RegisterIn):
    pass


class ActiveIn(BaseModel):
    active: bool


class SettingIn(BaseModel):
    value: str = Field(max_length=30)


class AuditOut(Orm):
    id: int
    actor_id: int | None
    action: str
    entity: str
    entity_id: str
    ip_address: str | None
    details: dict
    created_at: datetime


class FraudOut(Orm):
    id: int
    customer_id: int
    transaction_id: int | None
    rule: str
    severity: AlertSeverity
    detail: str
    resolved: bool
    created_at: datetime


class CashFlowPoint(BaseModel):
    month: str
    income: Decimal
    expense: Decimal


class CustomerDashboardOut(BaseModel):
    total_balance: Decimal
    accounts: list[AccountOut]
    recent: list[TransactionOut]
    cash_flow: list[CashFlowPoint]
    cards: list[CardOut]
    loans: list[LoanOut]
    unread_notifications: int


class DailyPoint(BaseModel):
    date: str
    count: int
    volume: Decimal
    revenue: Decimal


class AdminDashboardOut(BaseModel):
    total_users: int
    total_accounts: int
    total_holdings: Decimal
    open_fraud_alerts: int
    transactions_today: int
    series: list[DailyPoint]
    recent_activity: list[AuditOut]
