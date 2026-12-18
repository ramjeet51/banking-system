from typing import Literal

from fastapi import APIRouter, Depends, Response
from sqlalchemy import or_

from app.auth.dependencies import staff_only
from app.controllers.deps import service
from app.models import Account, Beneficiary, Card, Customer, Document, Loan, Ticket, User
from app.models.enums import (AccountStatus, BeneficiaryStatus, CardStatus, KycStatus,
                              LoanStatus, TicketStatus)
from app.schemas import schemas as s
from app.services.accounts import AccountService
from app.services.beneficiaries import BeneficiaryService
from app.services.cards import CardService
from app.services.customers import CustomerService
from app.services.dashboard import DashboardService
from app.services.documents import DocumentService
from app.services.loans import LoanService

router = APIRouter(prefix="/staff", tags=["Employee"], dependencies=[Depends(staff_only)])


@router.get("/dashboard")
def dashboard(svc: DashboardService = Depends(service(DashboardService))) -> dict[str, int]:
    return svc.employee()


@router.get("/customers", response_model=list[s.ProfileOut])
def customers(kyc: KycStatus | None = None, search: str | None = None,
              svc: CustomerService = Depends(service(CustomerService))):
    filters = [User.role == "customer"]
    if kyc:
        filters.append(Customer.kyc_status == kyc)
    if search:
        filters.append(or_(User.full_name.icontains(search, autoescape=True),
                           User.email.icontains(search, autoescape=True)))
    return svc.users.list(*filters)


@router.post("/customers/{customer_id}/kyc", response_model=s.ProfileOut)
def review_kyc(customer_id: int, body: s.DecisionIn, user: User = Depends(staff_only),
               svc: CustomerService = Depends(service(CustomerService))):
    return svc.review_kyc(user.id, customer_id, body.approve, body.note)


@router.get("/customers/{customer_id}/documents", response_model=list[s.DocumentOut])
def customer_documents(customer_id: int,
                       svc: DocumentService = Depends(service(DocumentService))):
    return svc.repo.list(Document.customer_id == customer_id)


@router.get("/documents/{document_id}")
def download_document(document_id: int, user: User = Depends(staff_only),
                      svc: DocumentService = Depends(service(DocumentService))):
    document, data = svc.read(document_id, user.id, is_staff=True)
    return Response(data, media_type=document.content_type, headers={
        "Content-Disposition": f'attachment; filename="{document.filename}"'})


@router.get("/accounts/pending", response_model=list[s.AccountOut])
def pending_accounts(svc: AccountService = Depends(service(AccountService))):
    return svc.repo.list(Account.status == AccountStatus.PENDING)


@router.post("/accounts/{account_id}/decision", response_model=s.AccountOut)
def decide_account(account_id: int, body: s.DecisionIn, user: User = Depends(staff_only),
                   svc: AccountService = Depends(service(AccountService))):
    return svc.change_status(user.id, account_id, "approve" if body.approve else "reject",
                             body.note)


@router.get("/beneficiaries/pending", response_model=list[s.BeneficiaryOut])
def pending_beneficiaries(svc: BeneficiaryService = Depends(service(BeneficiaryService))):
    return svc.repo.list(Beneficiary.status == BeneficiaryStatus.PENDING)


@router.post("/beneficiaries/{beneficiary_id}/decision", response_model=s.BeneficiaryOut)
def decide_beneficiary(beneficiary_id: int, body: s.DecisionIn, user: User = Depends(staff_only),
                       svc: BeneficiaryService = Depends(service(BeneficiaryService))):
    return svc.review(user.id, beneficiary_id, body.approve)


@router.get("/cards/pending", response_model=list[s.CardOut])
def pending_cards(svc: CardService = Depends(service(CardService))):
    return svc.repo.list(Card.status == CardStatus.PENDING)


@router.post("/cards/{card_id}/decision", response_model=s.CardOut)
def decide_card(card_id: int, body: s.DecisionIn, user: User = Depends(staff_only),
                svc: CardService = Depends(service(CardService))):
    return svc.review(user.id, card_id, body.approve)


@router.post("/cards/{card_id}/{action}", response_model=s.CardOut)
def block_card(card_id: int, action: Literal["block", "unblock"], body: s.BlockIn,
               user: User = Depends(staff_only),
               svc: CardService = Depends(service(CardService))):
    return svc.set_blocked(card_id, user.id, action == "block", body.reason, by_bank=True)


@router.get("/loans", response_model=list[s.LoanOut])
def loan_queue(status: LoanStatus | None = None,
               svc: LoanService = Depends(service(LoanService))):
    wanted = [status] if status else [LoanStatus.SUBMITTED, LoanStatus.UNDER_REVIEW]
    return svc.repo.list(Loan.status.in_(wanted))


@router.get("/loans/{loan_id}")
def loan_detail(loan_id: int, svc: LoanService = Depends(service(LoanService))) -> dict:
    from app.core.security import FieldCipher
    loan = svc.repo.require(loan_id)
    return {"loan": s.LoanOut.model_validate(loan),
            "customer": s.ProfileOut.model_validate(loan.customer),
            "monthly_income": FieldCipher.decrypt(loan.monthly_income_enc),
            "required_documents": loan.required_documents(),
            "missing_documents": svc.missing_documents(loan)}


@router.post("/loans/{loan_id}/review", response_model=s.LoanOut)
def start_review(loan_id: int, user: User = Depends(staff_only),
                 svc: LoanService = Depends(service(LoanService))):
    return svc.start_review(user.id, loan_id)


@router.post("/loans/{loan_id}/decision", response_model=s.LoanOut)
def decide_loan(loan_id: int, body: s.DecisionIn, user: User = Depends(staff_only),
                svc: LoanService = Depends(service(LoanService))):
    return svc.decide(user.id, loan_id, body.approve, body.note)


@router.get("/tickets", response_model=list[s.TicketOut])
def tickets(status: TicketStatus | None = None,
            svc: CustomerService = Depends(service(CustomerService))):
    return svc.tickets.list(*([Ticket.status == status] if status else []))


@router.post("/tickets/{ticket_id}/reply", response_model=s.TicketOut)
def reply(ticket_id: int, body: s.TicketReplyIn, user: User = Depends(staff_only),
          svc: CustomerService = Depends(service(CustomerService))):
    return svc.answer_ticket(user.id, ticket_id, body.reply, body.status)
