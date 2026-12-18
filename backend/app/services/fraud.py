"""Fraud rules are polymorphic; add a class and register it in RULES. Alerts do not block."""
from abc import ABC, abstractmethod
from datetime import timedelta

from app.core.config import get_settings
from app.core.security import utcnow
from app.models import Beneficiary, FraudAlert, Transaction
from app.models.enums import AlertSeverity
from app.repositories.repositories import FraudRepository, TransactionRepository


class FraudRule(ABC):
    name: str
    severity: AlertSeverity

    def __init__(self, service):
        self.service = service

    @abstractmethod
    def check(self, txn: Transaction, beneficiary: Beneficiary | None) -> str | None:
        """Return a description when suspicious."""


class LargeAmountRule(FraudRule):
    name, severity = "large_amount", AlertSeverity.MEDIUM

    def check(self, txn, beneficiary):
        limit = self.service.bank.policy("FRAUD_LARGE_AMOUNT")
        return f"Amount {txn.amount} is at or above {limit}" if txn.amount >= limit else None


class VelocityRule(FraudRule):
    name, severity = "velocity", AlertSeverity.MEDIUM

    def check(self, txn, beneficiary):
        s = get_settings()
        since = utcnow() - timedelta(minutes=s.FRAUD_VELOCITY_MINUTES)
        count = TransactionRepository(self.service.db).outgoing_count_since(txn.initiated_by, since)
        if count >= s.FRAUD_VELOCITY_COUNT:
            return f"{count} outgoing transactions within {s.FRAUD_VELOCITY_MINUTES} minutes"
        return None


class NewBeneficiaryRule(FraudRule):
    name, severity = "new_beneficiary", AlertSeverity.HIGH

    def check(self, txn, beneficiary):
        if (beneficiary and beneficiary.verified_at
                and utcnow() - beneficiary.verified_at < timedelta(hours=24)
                and txn.amount >= self.service.bank.policy("FRAUD_LARGE_AMOUNT") / 2):
            return "Large payment to a beneficiary verified less than 24 hours ago"
        return None


RULES: tuple[type[FraudRule], ...] = (LargeAmountRule, VelocityRule, NewBeneficiaryRule)


def screen(service, txn: Transaction, customer_id: int,
           beneficiary: Beneficiary | None = None) -> None:
    repo = FraudRepository(service.db)
    for rule_class in RULES:
        rule = rule_class(service)
        detail = rule.check(txn, beneficiary)
        if detail:
            repo.add(FraudAlert(customer_id=customer_id, transaction_id=txn.id, rule=rule.name,
                                severity=rule.severity, detail=detail))
