from datetime import date
from decimal import Decimal

from app.core.config import get_settings
from app.core.exceptions import BusinessRuleError, ConflictError
from app.core.security import FieldCipher
from app.models import Card, CreditCard, Customer, DebitCard, Transaction
from app.models.enums import (AccountStatus, AccountType, CardStatus, CardType,
                              NotificationCategory, TxnType)
from app.repositories.repositories import (AccountRepository, CardRepository,
                                           TransactionRepository)
from app.services.base import BaseService
from app.services.ledger import Ledger


class CardService(BaseService):
    def __init__(self, db, ctx=None):
        super().__init__(db, ctx)
        self.repo = CardRepository(db)
        self.accounts = AccountRepository(db)

    def list_for(self, customer_id: int) -> list[Card]:
        return self.repo.list(Card.customer_id == customer_id)

    def request(self, customer: Customer, card_type: CardType, account_id: int) -> Card:
        account = self.accounts.require_owned(account_id, customer.id, lock=True)
        if (account.status != AccountStatus.ACTIVE
                or account.account_type == AccountType.FIXED_DEPOSIT):
            raise BusinessRuleError("Choose an active savings or current account")
        live = (CardStatus.PENDING, CardStatus.ACTIVE, CardStatus.BLOCKED)
        if self.repo.one(Card.customer_id == customer.id, Card.account_id == account.id,
                         Card.card_type == card_type, Card.status.in_(live)):
            raise ConflictError("You already have this card")
        number, today = self.bank.new_card_number(), self.bank.today()
        fields = dict(customer_id=customer.id, account_id=account.id,
                      pan_enc=FieldCipher.encrypt(number), last4=number[-4:],
                      expiry=date(today.year + 5, today.month, 1))
        if card_type == CardType.DEBIT:
            card = DebitCard(status=CardStatus.ACTIVE, **fields)
        else:  # credit needs a staff decision
            card = CreditCard(status=CardStatus.PENDING,
                              credit_limit=self.bank.policy("CREDIT_CARD_DEFAULT_LIMIT"), **fields)
        self.repo.add(card)
        self.audit.record(customer.id, "card.requested", "card", card.id, type=card_type.value)
        self.commit()
        return card

    def review(self, staff_id: int, card_id: int, approve: bool) -> Card:
        card = self.repo.lock(card_id)
        if card.status != CardStatus.PENDING:
            raise ConflictError("Card is not awaiting review")
        card.status = CardStatus.ACTIVE if approve else CardStatus.REJECTED
        self._notify(card, "Card application " + ("approved" if approve else "declined"))
        self.audit.record(staff_id, f"card.{card.status.value}", "card", card.id)
        self.commit()
        return card

    def set_blocked(self, card_id: int, actor_id: int, blocked: bool, reason: str = "",
                    by_bank: bool = False) -> Card:
        card = (self.repo.lock(card_id) if by_bank
                else self.repo.require_owned(card_id, actor_id, lock=True))
        expected = CardStatus.ACTIVE if blocked else CardStatus.BLOCKED
        if card.status != expected:
            raise ConflictError(f"Card is {card.status.value}")
        if not blocked and card.blocked_by_bank and not by_bank:
            raise BusinessRuleError("This card was blocked by the bank. Contact support.")
        card.status = CardStatus.BLOCKED if blocked else CardStatus.ACTIVE
        card.block_reason = reason if blocked else None
        card.blocked_by_bank = blocked and by_bank
        self._notify(card, "Card blocked" if blocked else "Card unblocked")
        self.audit.record(actor_id, "card.blocked" if blocked else "card.unblocked", "card",
                          card.id, reason=reason)
        self.commit()
        return card

    def purchase(self, customer: Customer, card_id: int, amount: Decimal,
                 merchant: str) -> Transaction:
        """Simulates a merchant authorisation; a real deployment receives these from a network."""
        if not get_settings().SIMULATE_EXTERNAL_RAIL:
            raise BusinessRuleError("Card simulation is disabled")
        card = self.repo.require_owned(card_id, customer.id, lock=True)
        card.ensure_usable(self.bank.today())
        ledger = Ledger(self.db)
        if isinstance(card, CreditCard):
            card.charge(amount)
            txn = ledger.post(TxnType.CARD_PURCHASE, amount, card_id=card.id,
                              initiated_by=customer.id, description=merchant)
        else:
            account = self.accounts.lock(card.account_id)
            txn = ledger.post(TxnType.CARD_PURCHASE, amount, debit=account, card_id=card.id,
                              initiated_by=customer.id, description=merchant)
        self._notify(card, f"Purchase of {amount:,.2f} at {merchant}")
        self.commit()
        return txn

    def pay_bill(self, customer: Customer, card_id: int, account_id: int,
                 amount: Decimal) -> Card:
        card = self.repo.require_owned(card_id, customer.id, lock=True)
        if not isinstance(card, CreditCard):
            raise BusinessRuleError("Only credit cards have a bill")
        account = self.accounts.require_owned(account_id, customer.id, lock=True)
        card.repay(amount)
        Ledger(self.db).post(TxnType.CARD_PAYMENT, amount, debit=account, card_id=card.id,
                             initiated_by=customer.id, description="Credit card payment")
        self.audit.record(customer.id, "card.bill_paid", "card", card.id)
        self.commit()
        return card

    def transactions(self, customer_id: int, card_id: int) -> list[Transaction]:
        card = self.repo.require_owned(card_id, customer_id)
        return TransactionRepository(self.db).list(Transaction.card_id == card.id, limit=100)

    def _notify(self, card: Card, title: str) -> None:
        self.notifier.notify(card.customer, NotificationCategory.SECURITY, title,
                             f"{title} (card ending {card.last4}).")
