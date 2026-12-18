from decimal import Decimal

from app.core.exceptions import BusinessRuleError, ConflictError
from app.core.security import FieldCipher, utcnow
from app.database.base import ZERO
from app.models import (Customer, Document, EducationLoan, HomeLoan, Loan, PersonalLoan,
                        VehicleLoan)
from app.models.enums import (AccountStatus, AccountType, KycStatus, LoanStatus, LoanType,
                              NotificationCategory, TxnType)
from app.models.products import calculate_emi
from app.repositories.repositories import AccountRepository, DocumentRepository, LoanRepository
from app.services.base import BaseService
from app.services.ledger import Ledger

LOAN_CLASSES: dict[LoanType, type[Loan]] = {
    LoanType.PERSONAL: PersonalLoan, LoanType.HOME: HomeLoan,
    LoanType.VEHICLE: VehicleLoan, LoanType.EDUCATION: EducationLoan,
}
OPEN = (LoanStatus.SUBMITTED, LoanStatus.UNDER_REVIEW)


class LoanService(BaseService):
    def __init__(self, db, ctx=None):
        super().__init__(db, ctx)
        self.repo = LoanRepository(db)
        self.accounts = AccountRepository(db)

    def rate_for(self, loan_type: LoanType) -> Decimal:
        return self.bank.policy(LOAN_CLASSES[loan_type].rate_setting)

    def quote(self, loan_type: LoanType, principal: Decimal, months: int) -> dict:
        rate = self.rate_for(loan_type)
        emi = calculate_emi(principal, rate, months)
        return {"annual_rate": rate, "emi": emi, "total_payment": emi * months,
                "total_interest": emi * months - principal}

    def list_for(self, customer_id: int) -> list[Loan]:
        return self.repo.list(Loan.customer_id == customer_id)

    def apply(self, customer: Customer, loan_type: LoanType, principal: Decimal, months: int,
              account_id: int, purpose: str, monthly_income: Decimal) -> Loan:
        if customer.kyc_status != KycStatus.VERIFIED:
            raise BusinessRuleError("Complete KYC verification first")
        account = self.accounts.require_owned(account_id, customer.id)
        if (account.status != AccountStatus.ACTIVE
                or account.account_type == AccountType.FIXED_DEPOSIT):
            raise BusinessRuleError("Choose an active savings or current account")
        if self.repo.count(Loan.customer_id == customer.id, Loan.status.in_(OPEN)) >= 3:
            raise ConflictError("You already have several applications in progress")
        rate = self.rate_for(loan_type)
        loan = LOAN_CLASSES[loan_type](
            customer_id=customer.id, account_id=account.id, principal=principal,
            tenure_months=months, annual_rate=rate, purpose=purpose,
            emi=calculate_emi(principal, rate, months),
            monthly_income_enc=FieldCipher.encrypt(str(monthly_income)))
        loan.validate_request()
        self.repo.add(loan)
        self._notify(loan, customer, "Application received")
        self.audit.record(customer.id, "loan.applied", "loan", loan.id)
        self.commit()
        return loan

    def missing_documents(self, loan: Loan) -> list[str]:
        have = {d.kind for d in DocumentRepository(self.db).list(
            Document.customer_id == loan.customer_id,
            (Document.loan_id == loan.id) | (Document.loan_id.is_(None)))}
        return [k for k in loan.required_documents() if k not in have]

    def start_review(self, staff_id: int, loan_id: int) -> Loan:
        loan = self.repo.lock(loan_id)
        if loan.status != LoanStatus.SUBMITTED:
            raise ConflictError("Loan is not awaiting review")
        loan.status, loan.reviewed_by = LoanStatus.UNDER_REVIEW, staff_id
        self._notify(loan, loan.customer, "Application under review")
        self.audit.record(staff_id, "loan.review_started", "loan", loan.id)
        self.commit()
        return loan

    def decide(self, staff_id: int, loan_id: int, approve: bool, note: str) -> Loan:
        loan = self.repo.lock(loan_id)
        if loan.status != LoanStatus.UNDER_REVIEW:
            raise ConflictError("Start the review before deciding")
        loan.review_note, loan.reviewed_by = note, staff_id
        if not approve:
            loan.status = LoanStatus.REJECTED
            self._notify(loan, loan.customer, "Application declined")
        else:
            if missing := self.missing_documents(loan):
                raise BusinessRuleError("Missing documents: " + ", ".join(missing))
            account = self.accounts.lock(loan.account_id)
            loan.status, loan.outstanding = LoanStatus.ACTIVE, loan.principal
            loan.disbursed_at = utcnow()
            Ledger(self.db).post(TxnType.LOAN_DISBURSEMENT, loan.principal, credit=account,
                                 loan_id=loan.id, initiated_by=staff_id,
                                 description=f"{loan.loan_type.value.title()} loan disbursement")
            self._notify(loan, loan.customer, "Loan approved and disbursed")
        self.audit.record(staff_id, f"loan.{loan.status.value}", "loan", loan.id, note=note)
        self.commit()
        return loan

    def pay_emi(self, customer: Customer, loan_id: int, account_id: int) -> Loan:
        loan = self.repo.require_owned(loan_id, customer.id, lock=True)
        if loan.status != LoanStatus.ACTIVE:
            raise BusinessRuleError("Loan is not active")
        account = self.accounts.require_owned(account_id, customer.id, lock=True)
        principal, interest = loan.next_payment()
        Ledger(self.db).post(TxnType.LOAN_REPAYMENT, principal + interest, debit=account,
                             loan_id=loan.id, initiated_by=customer.id, revenue_amount=interest,
                             description=f"EMI {loan.paid_installments + 1} of "
                                         f"{loan.tenure_months}")
        loan.outstanding -= principal
        loan.paid_installments += 1
        if loan.outstanding <= ZERO:
            loan.status = LoanStatus.CLOSED
            self._notify(loan, customer, "Loan fully repaid")
        else:
            self._notify(loan, customer, "EMI received")
        self.audit.record(customer.id, "loan.emi_paid", "loan", loan.id)
        self.commit()
        return loan

    def _notify(self, loan: Loan, customer: Customer, title: str) -> None:
        self.notifier.notify(customer, NotificationCategory.LOAN, title,
                             f"{title}: {loan.loan_type.value} loan of {loan.principal:,.2f}.")
