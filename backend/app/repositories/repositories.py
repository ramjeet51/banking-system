from datetime import datetime
from decimal import Decimal

from sqlalchemy import and_, func, or_, select

from app.database.base import ZERO
from app.models import (Account, AuditLog, Beneficiary, Card, Document, FraudAlert, Loan,
                        Notification, ScheduledTransfer, SystemSetting, Ticket, Transaction, User,
                        UserSession)
from app.models.enums import TxnStatus, TxnType
from app.repositories.base import BaseRepository

OUTGOING = (TxnType.WITHDRAWAL, TxnType.INTERNAL_TRANSFER, TxnType.EXTERNAL_TRANSFER)


class UserRepository(BaseRepository[User]):
    model = User

    def by_email(self, email: str) -> User | None:
        return self.one(User.email == email.lower())

    def exists_email_or_phone(self, email: str, phone: str) -> bool:
        return self.one(or_(User.email == email.lower(), User.phone == phone)) is not None


class SessionRepository(BaseRepository[UserSession]):
    model = UserSession

    def by_refresh_hash(self, digest: str) -> UserSession | None:
        stmt = select(UserSession).where(or_(UserSession.refresh_hash == digest,
                                             UserSession.previous_refresh_hash == digest))
        return self.db.scalar(stmt.with_for_update().execution_options(populate_existing=True))

    def known_device(self, user_id: int, device_hash: str) -> bool:
        return self.one(UserSession.user_id == user_id,
                        UserSession.device_hash == device_hash) is not None

    def revoke_all(self, user_id: int, now: datetime, except_id: str | None = None) -> None:
        for s in self.list(UserSession.user_id == user_id, UserSession.revoked_at.is_(None),
                           limit=1000):
            if s.id != except_id:
                s.revoked_at = now


class AccountRepository(BaseRepository[Account]):
    model = Account

    def by_number(self, number: str) -> Account | None:
        return self.one(Account.account_number == number)

    def lock_many(self, ids: list[int]) -> dict[int, Account]:
        """Row locks are always taken in id order so concurrent transfers cannot deadlock."""
        stmt = (select(Account).where(Account.id.in_(ids)).order_by(Account.id)
                .with_for_update().execution_options(populate_existing=True))
        return {a.id: a for a in self.db.scalars(stmt)}


class TransactionRepository(BaseRepository[Transaction]):
    model = Transaction

    def by_idempotency(self, user_id: int, key: str) -> Transaction | None:
        return self.one(Transaction.initiated_by == user_id, Transaction.idempotency_key == key)

    def for_accounts(self, account_ids: list[int], card_ids: list[int] | None = None):
        clauses = [Transaction.debit_account_id.in_(account_ids),
                   Transaction.credit_account_id.in_(account_ids)]
        if card_ids:
            clauses.append(Transaction.card_id.in_(card_ids))
        return select(Transaction).where(or_(*clauses)).order_by(
            Transaction.created_at.desc(), Transaction.id.desc())

    def outgoing_total_since(self, account_id: int, since: datetime) -> Decimal:
        return self.db.scalar(select(func.coalesce(func.sum(Transaction.amount), ZERO)).where(
            Transaction.debit_account_id == account_id, Transaction.type.in_(OUTGOING),
            Transaction.status != TxnStatus.FAILED, Transaction.created_at >= since))

    def outgoing_count_since(self, user_id: int, since: datetime) -> int:
        return self.count(Transaction.initiated_by == user_id, Transaction.type.in_(OUTGOING),
                          Transaction.created_at >= since)

    def ledger(self, account_id: int, start: datetime, end: datetime) -> list[Transaction]:
        """Entries that actually moved this account's balance, oldest first."""
        stmt = select(Transaction).where(
            self._moved(account_id), Transaction.created_at >= start, Transaction.created_at < end
        ).order_by(Transaction.created_at, Transaction.id)
        return list(self.db.scalars(stmt))

    def balance_before(self, account_id: int, moment: datetime) -> Decimal:
        txn = self.db.scalar(select(Transaction).where(
            self._moved(account_id), Transaction.created_at < moment
        ).order_by(Transaction.created_at.desc(), Transaction.id.desc()).limit(1))
        if txn is None:
            return ZERO
        return (txn.debit_balance_after if txn.debit_account_id == account_id
                else txn.credit_balance_after)

    @staticmethod
    def _moved(account_id: int):
        return or_(
            and_(Transaction.debit_account_id == account_id,
                 Transaction.debit_balance_after.is_not(None)),
            and_(Transaction.credit_account_id == account_id,
                 Transaction.credit_balance_after.is_not(None)))


class BeneficiaryRepository(BaseRepository[Beneficiary]):
    model = Beneficiary


class ScheduleRepository(BaseRepository[ScheduledTransfer]):
    model = ScheduledTransfer


class LoanRepository(BaseRepository[Loan]):
    model = Loan


class CardRepository(BaseRepository[Card]):
    model = Card


class NotificationRepository(BaseRepository[Notification]):
    model = Notification


class AuditRepository(BaseRepository[AuditLog]):
    model = AuditLog


class FraudRepository(BaseRepository[FraudAlert]):
    model = FraudAlert


class DocumentRepository(BaseRepository[Document]):
    model = Document


class TicketRepository(BaseRepository[Ticket]):
    model = Ticket


class SettingRepository(BaseRepository[SystemSetting]):
    model = SystemSetting
