"""Periodic jobs: `python -m app.worker`. Notification delivery runs in `rq worker`."""
import logging
import signal
import threading

from sqlalchemy import select

from app.core.config import get_settings
from app.database.session import get_sessionmaker
from app.models import FixedDepositAccount
from app.models.enums import AccountStatus, TxnType
from app.services.base import BaseService
from app.services.ledger import Ledger
from app.services.transactions import TransactionService

log = logging.getLogger("scheduler")


def mature_deposits(db) -> int:
    service = BaseService(db)
    stmt = select(FixedDepositAccount).where(
        FixedDepositAccount.status == AccountStatus.ACTIVE,
        FixedDepositAccount.interest_paid.is_(False),
        FixedDepositAccount.maturity_date <= service.bank.today()
    ).with_for_update(skip_locked=True)
    deposits = list(db.scalars(stmt))
    for deposit in deposits:
        interest = deposit.maturity_interest()
        if interest > 0:
            Ledger(db).post(TxnType.INTEREST, interest, credit=deposit,
                            description="Fixed deposit maturity interest")
        deposit.interest_paid = True
    service.commit()
    return len(deposits)


def run_once() -> None:
    for job in (lambda db: TransactionService(db).run_due_schedules(),
                lambda db: TransactionService(db).settle_external(), mature_deposits):
        with get_sessionmaker()() as db:
            try:
                job(db)
            except Exception:
                log.exception("scheduled job failed")
                db.rollback()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    while not stop.is_set():
        run_once()
        stop.wait(get_settings().SCHEDULER_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
