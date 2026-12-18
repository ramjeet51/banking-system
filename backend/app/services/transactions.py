import logging
from datetime import datetime, timedelta
from decimal import Decimal

from app.core.config import get_settings
from app.core.exceptions import AppError, BusinessRuleError, ConflictError, NotFoundError
from app.core.security import utcnow
from app.database.base import ZERO
from app.models import Account, Beneficiary, Customer, ScheduledTransfer, Transaction
from app.models.enums import (AccountType, BeneficiaryStatus, Frequency, NotificationCategory,
                              ScheduleStatus, TxnStatus, TxnType)
from app.repositories.repositories import (AccountRepository, BeneficiaryRepository,
                                           ScheduleRepository, TransactionRepository)
from app.services import fraud
from app.services.base import BaseService
from app.services.ledger import Ledger
from app.services.rails import get_rail

log = logging.getLogger("transactions")


class TransactionService(BaseService):
    def __init__(self, db, ctx=None):
        super().__init__(db, ctx)
        self.repo = TransactionRepository(db)
        self.accounts = AccountRepository(db)
        self.beneficiaries = BeneficiaryRepository(db)
        self.schedules = ScheduleRepository(db)
        self.ledger = Ledger(db)

    # -- queries -------------------------------------------------------------
    def history(self, customer_id: int, page: int, size: int, account_id: int | None = None,
                type_: TxnType | None = None, status: TxnStatus | None = None,
                search: str | None = None):
        from app.models import Card
        from app.repositories.repositories import CardRepository
        if account_id:
            ids, cards = [self.accounts.require_owned(account_id, customer_id).id], None
        else:
            ids = [a.id for a in self.accounts.list(Account.customer_id == customer_id)]
            cards = [c.id for c in CardRepository(self.db).list(Card.customer_id == customer_id)]
        stmt = self.repo.for_accounts(ids, cards)
        if type_:
            stmt = stmt.where(Transaction.type == type_)
        if status:
            stmt = stmt.where(Transaction.status == status)
        if search:
            stmt = stmt.where(Transaction.description.icontains(search, autoescape=True)
                              | Transaction.reference.icontains(search, autoescape=True))
        return self.repo.paginate(stmt, page, size)

    # -- cash in / out ---------------------------------------------------------
    def deposit(self, customer: Customer, account_id: int, amount: Decimal,
                key: str | None) -> Transaction:
        if not get_settings().ALLOW_SELF_SERVICE_DEPOSIT:
            raise BusinessRuleError("Online deposits are disabled. Visit a branch.")
        self._check_amount(amount)
        account = self.accounts.require_owned(account_id, customer.id, lock=True)
        if existing := self._replay(customer.id, key, TxnType.DEPOSIT, amount):
            return existing
        self._no_fixed_deposit(account)
        txn = self.ledger.post(TxnType.DEPOSIT, amount, credit=account, initiated_by=customer.id,
                               idempotency_key=key, description="Deposit")
        self._finish(customer, txn, NotificationCategory.DEPOSIT, "Deposit received",
                     f"{self._money(amount)} credited to account ending "
                     f"{account.account_number[-4:]}.")
        self.commit()
        return txn

    def withdraw(self, customer: Customer, account_id: int, amount: Decimal,
                 key: str | None) -> Transaction:
        self._check_amount(amount)
        account = self.accounts.require_owned(account_id, customer.id, lock=True)
        if existing := self._replay(customer.id, key, TxnType.WITHDRAWAL, amount):
            return existing
        self._check_daily_limit(account, amount)
        txn = self.ledger.post(TxnType.WITHDRAWAL, amount, debit=account, initiated_by=customer.id,
                               idempotency_key=key, description="Withdrawal")
        self._finish(customer, txn, NotificationCategory.WITHDRAWAL, "Withdrawal",
                     f"{self._money(amount)} withdrawn from account ending "
                     f"{account.account_number[-4:]}.")
        self.commit()
        return txn

    # -- transfers ---------------------------------------------------------------
    def transfer(self, customer: Customer, source_id: int, amount: Decimal, description: str = "",
                 beneficiary_id: int | None = None, destination_account_id: int | None = None,
                 key: str | None = None) -> Transaction:
        txn = self._transfer(customer, source_id, amount, description, beneficiary_id,
                             destination_account_id, key)
        self.commit()
        return txn

    def _transfer(self, customer, source_id, amount, description, beneficiary_id,
                  destination_account_id, key) -> Transaction:
        if (beneficiary_id is None) == (destination_account_id is None):
            raise BusinessRuleError("Choose either a beneficiary or one of your own accounts")
        self._check_amount(amount)
        source = self.accounts.require_owned(source_id, customer.id)

        beneficiary, destination_id = None, None
        if beneficiary_id is not None:
            beneficiary = self.beneficiaries.require_owned(beneficiary_id, customer.id)
            if beneficiary.status != BeneficiaryStatus.VERIFIED:
                raise BusinessRuleError("This beneficiary is not verified yet")
            if beneficiary.ifsc == self.bank.ifsc:
                found = self.accounts.by_number(beneficiary.account_number)
                if found is None:
                    raise NotFoundError("Beneficiary account no longer exists")
                destination_id = found.id
        else:
            destination_id = self.accounts.require_owned(destination_account_id, customer.id).id

        if destination_id == source.id:
            raise BusinessRuleError("Source and destination must differ")
        locked = self.accounts.lock_many([i for i in (source.id, destination_id) if i])
        source = locked[source.id]
        type_ = TxnType.INTERNAL_TRANSFER if destination_id else TxnType.EXTERNAL_TRANSFER
        if existing := self._replay(customer.id, key, type_, amount):
            return existing
        self._check_daily_limit(source, amount)
        text = description or "Transfer"

        if destination_id:
            destination = locked[destination_id]
            self._no_fixed_deposit(destination)
            txn = self.ledger.post(type_, amount, debit=source, credit=destination,
                                   initiated_by=customer.id, idempotency_key=key, description=text)
            if destination.customer_id != customer.id:
                self.notifier.notify(destination.customer, NotificationCategory.TRANSFER,
                                     "Money received", f"{self._money(amount)} received from "
                                     f"{customer.full_name}.")
        else:
            get_rail()  # fail before moving money if no rail is configured
            txn = self.ledger.post(
                type_, amount, debit=source, status=TxnStatus.PROCESSING, initiated_by=customer.id,
                idempotency_key=key, description=text, external_account=beneficiary.account_number,
                external_ifsc=beneficiary.ifsc, external_name=beneficiary.holder_name)
            fee = self.bank.policy("EXTERNAL_TRANSFER_FEE")
            if fee > ZERO:
                self.ledger.post(TxnType.FEE, fee, debit=source, initiated_by=customer.id,
                                 revenue_amount=fee,
                                 description=f"Transfer fee for {txn.reference}")

        self._finish(customer, txn, NotificationCategory.TRANSFER, "Transfer initiated"
                     if txn.status == TxnStatus.PROCESSING else "Transfer successful",
                     f"{self._money(amount)} sent from account ending "
                     f"{source.account_number[-4:]}. Ref {txn.reference}.", beneficiary)
        return txn

    # -- scheduled transfers -------------------------------------------------------
    def schedule(self, customer: Customer, source_id: int, beneficiary_id: int, amount: Decimal,
                 frequency: Frequency, start_at: datetime, runs: int,
                 description: str) -> ScheduledTransfer:
        self._check_amount(amount)
        self.accounts.require_owned(source_id, customer.id)
        beneficiary = self.beneficiaries.require_owned(beneficiary_id, customer.id)
        if beneficiary.status != BeneficiaryStatus.VERIFIED:
            raise BusinessRuleError("This beneficiary is not verified yet")
        if start_at <= utcnow():
            raise BusinessRuleError("Choose a future date and time")
        item = self.schedules.add(ScheduledTransfer(
            customer_id=customer.id, source_account_id=source_id, beneficiary_id=beneficiary_id,
            amount=amount, frequency=frequency, next_run_at=start_at, description=description,
            remaining_runs=1 if frequency == Frequency.ONCE else runs))
        self.audit.record(customer.id, "transfer.scheduled", "scheduled_transfer", item.id)
        self.commit()
        return item

    def cancel_schedule(self, customer_id: int, schedule_id: int) -> None:
        item = self.schedules.require_owned(schedule_id, customer_id, lock=True)
        if item.status != ScheduleStatus.ACTIVE:
            raise ConflictError("Schedule is not active")
        item.status = ScheduleStatus.CANCELLED
        self.commit()

    def run_due_schedules(self, limit: int = 50) -> int:
        """Safe to run from several workers: rows are claimed with SKIP LOCKED."""
        from sqlalchemy import select
        processed = 0
        for _ in range(limit):
            stmt = (select(ScheduledTransfer)
                    .where(ScheduledTransfer.status == ScheduleStatus.ACTIVE,
                           ScheduledTransfer.next_run_at <= utcnow())
                    .order_by(ScheduledTransfer.next_run_at).limit(1)
                    .with_for_update(skip_locked=True).execution_options(populate_existing=True))
            item = self.db.scalar(stmt)
            if item is None:
                break
            item_id, processed = item.id, processed + 1
            customer = self.db.get(Customer, item.customer_id)
            try:
                if not customer.is_active:
                    raise BusinessRuleError("Customer login is disabled")
                self._transfer(customer, item.source_account_id, item.amount,
                               item.description or "Scheduled transfer", item.beneficiary_id, None,
                               f"sched-{item.id}-{int(item.next_run_at.timestamp())}")
                self._advance(item, None)
            except (BusinessRuleError, NotFoundError, ConflictError) as exc:
                self.db.rollback()
                item = self.schedules.lock(item_id)
                if item.status != ScheduleStatus.ACTIVE or item.next_run_at > utcnow():
                    self.commit()
                    continue
                self._advance(item, exc.message)
                self.notifier.notify(self.db.get(Customer, item.customer_id),
                                     NotificationCategory.TRANSFER, "Scheduled transfer failed",
                                     exc.message)
            self.commit()
        return processed

    def settle_external(self, limit: int = 100) -> int:
        from sqlalchemy import select
        if not get_settings().SIMULATE_EXTERNAL_RAIL:
            return 0
        rail, settled = get_rail(), 0
        ids = [t.id for t in self.repo.list(Transaction.type == TxnType.EXTERNAL_TRANSFER,
                                            Transaction.status == TxnStatus.PROCESSING,
                                            limit=limit)]
        for txn_id in ids:
            txn = self.db.scalar(select(Transaction).where(
                Transaction.id == txn_id, Transaction.status == TxnStatus.PROCESSING)
                .with_for_update(skip_locked=True).execution_options(populate_existing=True))
            if txn is None:
                continue
            reason = rail.settle(txn)
            try:
                if reason is None:
                    txn.status, txn.completed_at = TxnStatus.COMPLETED, utcnow()
                else:
                    self._reverse(txn, reason)
                self.commit()
                settled += 1
            except AppError:  # e.g. refund to a blocked account: retry later, keep going
                self.db.rollback()
                log.exception("could not settle transaction %s", txn_id)
        return settled

    def _reverse(self, txn: Transaction, reason: str) -> None:
        account = self.accounts.lock(txn.debit_account_id)
        fee = self.repo.one(Transaction.type == TxnType.FEE,
                            Transaction.debit_account_id == account.id,
                            Transaction.description == f"Transfer fee for {txn.reference}")
        refund = txn.amount + (fee.amount if fee else ZERO)
        txn.status, txn.failure_reason = TxnStatus.FAILED, reason
        self.ledger.post(TxnType.REVERSAL, refund, credit=account,
                         revenue_amount=-fee.amount if fee else ZERO,
                         description=f"Reversal of {txn.reference}")
        self.notifier.notify(account.customer, NotificationCategory.TRANSFER, "Transfer failed",
                             f"{self._money(txn.amount)} was returned to your account: {reason}.")

    @staticmethod
    def _advance(item: ScheduledTransfer, error: str | None) -> None:
        item.last_error = error[:200] if error else None
        item.remaining_runs -= 1
        if item.remaining_runs <= 0:
            item.status = ScheduleStatus.FAILED if error else ScheduleStatus.COMPLETED
            return
        if item.frequency == Frequency.MONTHLY:
            from app.services.accounts import add_months
            next_day = add_months(item.next_run_at.date(), 1)
            item.next_run_at = item.next_run_at.replace(
                year=next_day.year, month=next_day.month, day=next_day.day)
        else:
            days = 1 if item.frequency == Frequency.DAILY else 7
            item.next_run_at += timedelta(days=days)

    # -- guards ----------------------------------------------------------------------
    def _finish(self, customer, txn, category, title, message,
                beneficiary: Beneficiary | None = None) -> None:
        self.notifier.notify(customer, category, title, message)
        fraud.screen(self, txn, customer.id, beneficiary)
        self.audit.record(customer.id, f"transaction.{txn.type.value}", "transaction", txn.id,
                          amount=str(txn.amount), reference=txn.reference)

    def _money(self, amount: Decimal) -> str:
        return f"{get_settings().CURRENCY} {amount:,.2f}"

    def _check_amount(self, amount: Decimal) -> None:
        maximum = self.bank.policy("MAX_TRANSACTION_AMOUNT")
        if amount <= 0 or amount > maximum:
            raise BusinessRuleError(f"Amount must be between 0.01 and {maximum}")

    def _check_daily_limit(self, account: Account, amount: Decimal) -> None:
        start, _ = self.bank.day_bounds(self.bank.today(), self.bank.today())
        limit = self.bank.policy("DAILY_TRANSFER_LIMIT")
        if self.repo.outgoing_total_since(account.id, start) + amount > limit:
            raise BusinessRuleError(f"Daily outgoing limit of {limit} exceeded")

    def _replay(self, user_id: int, key: str | None, type_: TxnType,
                amount: Decimal) -> Transaction | None:
        if not key:
            return None
        existing = self.repo.by_idempotency(user_id, key)
        if existing and (existing.type != type_ or existing.amount != amount):
            raise ConflictError("Idempotency key was already used for a different request")
        return existing

    @staticmethod
    def _no_fixed_deposit(account: Account) -> None:
        if account.account_type == AccountType.FIXED_DEPOSIT:
            raise BusinessRuleError("Money cannot be added to a fixed deposit")
