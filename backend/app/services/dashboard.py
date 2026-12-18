from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.database.base import ZERO
from app.models import (Account, AuditLog, Beneficiary, Card, Customer, FraudAlert, Loan,
                        Ticket, Transaction, User)
from app.models.enums import (AccountStatus, BeneficiaryStatus, CardStatus, KycStatus,
                              LoanStatus, TicketStatus, TxnStatus, TxnType)
from app.repositories.repositories import (AccountRepository, CardRepository, LoanRepository,
                                           TransactionRepository)
from app.services.accounts import add_months
from app.services.base import BaseService


class DashboardService(BaseService):
    def customer(self, customer: Customer) -> dict:
        accounts = AccountRepository(self.db).list(Account.customer_id == customer.id)
        cards = CardRepository(self.db).list(Card.customer_id == customer.id)
        loans = LoanRepository(self.db).list(Loan.customer_id == customer.id)
        ids = {a.id for a in accounts}
        repo = TransactionRepository(self.db)
        stmt = repo.for_accounts(list(ids), [c.id for c in cards])
        recent = list(self.db.scalars(stmt.limit(8)))

        first = self.bank.today().replace(day=1)
        months = [add_months(first, -i) for i in range(5, -1, -1)]
        flow = {m.strftime("%b"): {"month": m.strftime("%b"), "income": ZERO, "expense": ZERO}
                for m in months}
        since, _ = self.bank.day_bounds(months[0], months[0])
        for txn in self.db.scalars(stmt.where(Transaction.created_at >= since,
                                              Transaction.status != TxnStatus.FAILED,
                                              Transaction.type != TxnType.REVERSAL)):
            into, out = txn.credit_account_id in ids, txn.debit_account_id in ids
            key = txn.created_at.astimezone(self.bank.tz).strftime("%b")
            if into != out and key in flow:  # moves between own accounts are not cash flow
                flow[key]["income" if into else "expense"] += txn.amount

        total = sum((a.balance for a in accounts if a.status not in
                     (AccountStatus.CLOSED, AccountStatus.REJECTED, AccountStatus.PENDING)), ZERO)
        return {
            "total_balance": total, "accounts": accounts, "recent": recent,
            "cash_flow": list(flow.values()), "cards": cards,
            "loans": [x for x in loans if x.status != LoanStatus.REJECTED],
            "unread_notifications": self.notifier.unread_count(customer.id),
        }

    def employee(self) -> dict:
        week = self.bank.today() - timedelta(days=7)
        since, _ = self.bank.day_bounds(week, week)
        return {
            "pending_kyc": self._count(Customer, Customer.kyc_status == KycStatus.PENDING),
            "pending_accounts": self._count(Account, Account.status == AccountStatus.PENDING),
            "pending_beneficiaries": self._count(
                Beneficiary, Beneficiary.status == BeneficiaryStatus.PENDING),
            "pending_cards": self._count(Card, Card.status == CardStatus.PENDING),
            "loan_reviews": self._count(Loan, Loan.status.in_(
                (LoanStatus.SUBMITTED, LoanStatus.UNDER_REVIEW))),
            "open_tickets": self._count(Ticket, Ticket.status != TicketStatus.RESOLVED),
            "new_customers": self._count(Customer, Customer.created_at >= since),
        }

    def admin(self, days: int = 14) -> dict:
        today = self.bank.today()
        start_day = today - timedelta(days=days - 1)
        since, _ = self.bank.day_bounds(start_day, today)
        series = {start_day + timedelta(days=i): {
            "date": (start_day + timedelta(days=i)).isoformat(), "count": 0,
            "volume": ZERO, "revenue": ZERO} for i in range(days)}
        day = func.date(func.timezone(self.bank.config.TIMEZONE, Transaction.created_at))
        rows = self.db.execute(select(
            day, func.count(), func.coalesce(func.sum(Transaction.amount), ZERO),
            func.coalesce(func.sum(Transaction.revenue_amount), ZERO)
        ).where(Transaction.created_at >= since, Transaction.status != TxnStatus.FAILED
                ).group_by(day))
        for when, count, volume, revenue in rows:
            if when in series:
                series[when].update(count=count, volume=volume, revenue=revenue)
        held = self.db.scalar(select(func.coalesce(func.sum(Account._balance), ZERO)))
        return {
            "total_users": self._count(User), "total_accounts": self._count(Account),
            "total_holdings": Decimal(held),
            "open_fraud_alerts": self._count(FraudAlert, FraudAlert.resolved.is_(False)),
            "transactions_today": series[today]["count"], "series": list(series.values()),
            "recent_activity": list(self.db.scalars(
                select(AuditLog).order_by(AuditLog.id.desc()).limit(10))),
        }

    def _count(self, model, *filters) -> int:
        return self.db.scalar(select(func.count()).select_from(model).where(*filters))
