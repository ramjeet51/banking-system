from decimal import Decimal

from app.core.security import utcnow
from app.models import Account, Transaction
from app.models.enums import TxnStatus, TxnType
from app.repositories.repositories import TransactionRepository
from app.services.bank import Bank


class Ledger:
    """The only place money moves. Callers must hold row locks on the accounts involved."""

    def __init__(self, db):
        self.repo = TransactionRepository(db)

    def post(self, type_: TxnType, amount: Decimal, *, debit: Account | None = None,
             credit: Account | None = None, status: TxnStatus = TxnStatus.COMPLETED,
             **fields) -> Transaction:
        now = utcnow()  # stamped after locks are held, so order matches balance history
        txn = Transaction(reference=Bank.new_reference(), type=type_, amount=amount,
                          status=status, created_at=now,
                          completed_at=now if status == TxnStatus.COMPLETED else None, **fields)
        if debit is not None:
            txn.debit_balance_after = debit.debit(amount)
            txn.debit_account_id = debit.id
        if credit is not None:
            txn.credit_balance_after = credit.credit(amount)
            txn.credit_account_id = credit.id
        return self.repo.add(txn)
