from datetime import date
from decimal import Decimal

from app.core.exceptions import BusinessRuleError, ConflictError
from app.core.security import utcnow
from app.database.base import ZERO
from app.models import (Account, Card, CurrentAccount, Customer, FixedDepositAccount,
                        SavingsAccount, ScheduledTransfer, Transaction)
from app.models.enums import (AccountStatus, AccountType, CardStatus, KycStatus,
                              NotificationCategory, ScheduleStatus, TxnStatus, TxnType)
from app.repositories.repositories import (AccountRepository, CardRepository, ScheduleRepository,
                                           TransactionRepository)
from app.services.base import BaseService
from app.services.ledger import Ledger

STATUS_ACTIONS = {
    # action: (allowed current statuses, new status)
    "approve": ({AccountStatus.PENDING}, AccountStatus.ACTIVE),
    "reject": ({AccountStatus.PENDING}, AccountStatus.REJECTED),
    "freeze": ({AccountStatus.ACTIVE}, AccountStatus.FROZEN),
    "unfreeze": ({AccountStatus.FROZEN}, AccountStatus.ACTIVE),
    "block": ({AccountStatus.ACTIVE, AccountStatus.FROZEN}, AccountStatus.BLOCKED),
    "unblock": ({AccountStatus.BLOCKED}, AccountStatus.ACTIVE),
}


def add_months(start: date, months: int) -> date:
    import calendar
    index = start.month - 1 + months
    year, month = start.year + index // 12, index % 12 + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


class AccountService(BaseService):
    def __init__(self, db, ctx=None):
        super().__init__(db, ctx)
        self.repo = AccountRepository(db)

    def list_for(self, customer_id: int) -> list[Account]:
        return self.repo.list(Account.customer_id == customer_id)

    def get_for(self, account_id: int, customer_id: int) -> Account:
        return self.repo.require_owned(account_id, customer_id)

    def request_account(self, customer: Customer, account_type: AccountType) -> Account:
        self._require_kyc(customer)
        if account_type == AccountType.FIXED_DEPOSIT:
            raise BusinessRuleError("Open a fixed deposit from an existing account")
        if self.repo.count(Account.customer_id == customer.id,
                           Account.status == AccountStatus.PENDING) >= 3:
            raise ConflictError("You already have several applications awaiting approval")
        if account_type == AccountType.SAVINGS:
            account = SavingsAccount(minimum_balance=self.bank.policy("SAVINGS_MIN_BALANCE"))
        else:
            account = CurrentAccount(overdraft_limit=self.bank.policy("CURRENT_OVERDRAFT_LIMIT"))
        account.customer_id = customer.id
        account.account_number = self.bank.new_account_number()
        self.repo.add(account)
        self.audit.record(customer.id, "account.requested", "account", account.id)
        self.commit()
        return account

    def open_fixed_deposit(self, customer: Customer, source_id: int, amount: Decimal,
                           term_months: int) -> Account:
        self._require_kyc(customer)
        if amount < self.bank.policy("FD_MIN_AMOUNT"):
            raise BusinessRuleError(f"Minimum deposit is {self.bank.policy('FD_MIN_AMOUNT')}")
        source = self.repo.require_owned(source_id, customer.id, lock=True)
        if source.account_type == AccountType.FIXED_DEPOSIT:
            raise BusinessRuleError("Fund the deposit from a savings or current account")
        if amount > source.balance - source.minimum_balance:  # never fund from overdraft
            raise BusinessRuleError("Insufficient own funds for this deposit")
        deposit = self.repo.add(FixedDepositAccount(
            account_number=self.bank.new_account_number(), customer_id=customer.id,
            status=AccountStatus.ACTIVE, term_months=term_months,
            interest_rate=self.bank.policy("FD_ANNUAL_RATE"),
            maturity_date=add_months(self.bank.today(), term_months),
            funding_account_id=source.id))
        Ledger(self.db).post(TxnType.INTERNAL_TRANSFER, amount, debit=source, credit=deposit,
                             initiated_by=customer.id, description="Fixed deposit funding")
        self.audit.record(customer.id, "account.fd_opened", "account", deposit.id)
        self.commit()
        return deposit

    def close(self, customer: Customer, account_id: int) -> Account:
        probe = self.repo.require_owned(account_id, customer.id)
        ids = [probe.id]
        if isinstance(probe, FixedDepositAccount):
            ids.append(probe.funding_account_id)
        locked = self.repo.lock_many(ids)
        account = locked[probe.id]
        if account.status != AccountStatus.ACTIVE:
            raise BusinessRuleError("Only an active account can be closed")
        if TransactionRepository(self.db).count(Transaction.debit_account_id == account.id,
                                                Transaction.status == TxnStatus.PROCESSING):
            raise BusinessRuleError("Wait for pending transfers to settle before closing")
        if isinstance(account, FixedDepositAccount):
            target = locked[account.funding_account_id]
            if target.status != AccountStatus.ACTIVE:
                raise BusinessRuleError("The funding account must be active to receive the payout")
            amount = account.release()
            if amount > ZERO:
                txn_balance = target.credit(amount)
                self._record_release(account, target, amount, txn_balance, customer.id)
        elif account.balance != ZERO:
            raise BusinessRuleError("Withdraw or transfer the full balance before closing")
        account.status = AccountStatus.CLOSED
        for card in CardRepository(self.db).list(Card.account_id == account.id):
            card.status, card.blocked_by_bank = CardStatus.BLOCKED, True
            card.block_reason = "Linked account closed"
        for item in ScheduleRepository(self.db).list(
                ScheduledTransfer.source_account_id == account.id,
                ScheduledTransfer.status == ScheduleStatus.ACTIVE):
            item.status = ScheduleStatus.CANCELLED
        self.audit.record(customer.id, "account.closed", "account", account.id)
        self.commit()
        return account

    def _record_release(self, source, target, amount, target_balance, user_id) -> None:
        now = utcnow()
        self.db.add(Transaction(
            reference=self.bank.new_reference(), type=TxnType.INTERNAL_TRANSFER,
            status=TxnStatus.COMPLETED, amount=amount, debit_account_id=source.id,
            credit_account_id=target.id, debit_balance_after=ZERO,
            credit_balance_after=target_balance, initiated_by=user_id,
            description="Fixed deposit payout", created_at=now, completed_at=now))

    def change_status(self, actor_id: int, account_id: int, action: str,
                      reason: str = "") -> Account:
        allowed, new_status = STATUS_ACTIONS[action]
        account = self.repo.lock(account_id)
        if account.status not in allowed:
            raise ConflictError(f"Cannot {action} an account that is {account.status.value}")
        account.status = new_status
        self.notifier.notify(account.customer, NotificationCategory.SECURITY, "Account update",
                             f"Account ending {account.account_number[-4:]} is now "
                             f"{new_status.value}.")
        self.audit.record(actor_id, f"account.{action}", "account", account.id, reason=reason)
        self.commit()
        return account

    @staticmethod
    def _require_kyc(customer: Customer) -> None:
        if customer.kyc_status != KycStatus.VERIFIED:
            raise BusinessRuleError("Complete KYC verification first")
