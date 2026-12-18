from app.core.exceptions import BusinessRuleError, ConflictError
from app.core.security import utcnow
from app.models import Beneficiary, Customer
from app.models.enums import AccountStatus, AccountType, BeneficiaryStatus, NotificationCategory
from app.repositories.repositories import AccountRepository, BeneficiaryRepository
from app.services.base import BaseService


class BeneficiaryService(BaseService):
    def __init__(self, db, ctx=None):
        super().__init__(db, ctx)
        self.repo = BeneficiaryRepository(db)

    def list_for(self, customer_id: int) -> list[Beneficiary]:
        return self.repo.list(Beneficiary.customer_id == customer_id)

    def add(self, customer: Customer, data: dict) -> Beneficiary:
        self._validate(customer.id, data, None)
        item = self.repo.add(Beneficiary(customer_id=customer.id, **data))
        self.notifier.notify(customer, NotificationCategory.SECURITY, "Beneficiary added",
                             f"{item.nickname} was added and is awaiting verification.")
        self.audit.record(customer.id, "beneficiary.added", "beneficiary", item.id)
        self.commit()
        return item

    def update(self, customer: Customer, beneficiary_id: int, data: dict) -> Beneficiary:
        item = self.repo.require_owned(beneficiary_id, customer.id, lock=True)
        self._validate(customer.id, data, item.id)
        payee_changed = any(getattr(item, k) != data[k]
                            for k in ("account_number", "ifsc", "holder_name"))
        for field, value in data.items():
            setattr(item, field, value)
        if payee_changed:  # new destination details need a fresh review
            item.status, item.verified_at = BeneficiaryStatus.PENDING, None
        self.audit.record(customer.id, "beneficiary.updated", "beneficiary", item.id)
        self.commit()
        return item

    def remove(self, customer: Customer, beneficiary_id: int) -> None:
        item = self.repo.require_owned(beneficiary_id, customer.id)
        self.audit.record(customer.id, "beneficiary.deleted", "beneficiary", item.id)
        self.repo.delete(item)
        self.commit()

    def review(self, staff_id: int, beneficiary_id: int, approve: bool) -> Beneficiary:
        item = self.repo.lock(beneficiary_id)
        if item.status != BeneficiaryStatus.PENDING:
            raise ConflictError("Beneficiary has already been reviewed")
        item.status = BeneficiaryStatus.VERIFIED if approve else BeneficiaryStatus.REJECTED
        item.verified_at = utcnow() if approve else None
        self.notifier.notify(item.customer, NotificationCategory.SECURITY, "Beneficiary reviewed",
                             f"{item.nickname} was {item.status.value}.")
        self.audit.record(staff_id, f"beneficiary.{item.status.value}", "beneficiary", item.id)
        self.commit()
        return item

    def _validate(self, customer_id: int, data: dict, current_id: int | None) -> None:
        duplicate = self.repo.one(Beneficiary.customer_id == customer_id,
                                  Beneficiary.account_number == data["account_number"],
                                  Beneficiary.ifsc == data["ifsc"])
        if duplicate and duplicate.id != current_id:
            raise ConflictError("This beneficiary already exists")
        if data["ifsc"] == self.bank.ifsc:
            account = AccountRepository(self.db).by_number(data["account_number"])
            if (account is None or account.status == AccountStatus.CLOSED
                    or account.account_type == AccountType.FIXED_DEPOSIT):
                raise BusinessRuleError("No eligible account with that number at this bank")
            if account.customer_id == customer_id:
                raise BusinessRuleError("Your own accounts do not need to be beneficiaries")
