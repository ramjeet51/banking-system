"""Outbound payment rail. Replace SimulatedRail with a real gateway integration."""
from abc import ABC, abstractmethod

from app.core.config import get_settings
from app.core.exceptions import BusinessRuleError
from app.models import Transaction


class PaymentRail(ABC):
    @abstractmethod
    def settle(self, txn: Transaction) -> str | None:
        """Return None on success or the failure reason."""


class SimulatedRail(PaymentRail):
    """Demo rail: destination numbers ending in 0000 are rejected."""

    def settle(self, txn: Transaction) -> str | None:
        if txn.external_account and txn.external_account.endswith("0000"):
            return "Rejected by beneficiary bank"
        return None


def get_rail() -> PaymentRail:
    if get_settings().SIMULATE_EXTERNAL_RAIL:
        return SimulatedRail()
    raise BusinessRuleError("External transfers are not available: no payment rail configured")
