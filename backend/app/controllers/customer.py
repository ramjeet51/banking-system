from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile

from app.auth.dependencies import current_user, customer_only
from app.controllers.deps import idempotency_key, service
from app.core.config import get_settings
from app.models import Customer, User
from app.models.enums import TxnStatus, TxnType
from app.schemas import schemas as s
from app.services.accounts import AccountService
from app.services.beneficiaries import BeneficiaryService
from app.services.cards import CardService
from app.services.customers import CustomerService
from app.services.dashboard import DashboardService
from app.services.documents import DocumentService
from app.services.loans import LoanService
from app.services.statements import EXPORTERS, StatementService
from app.services.transactions import TransactionService

accounts_svc = service(AccountService)
txn_svc = service(TransactionService)
ben_svc = service(BeneficiaryService)
loan_svc = service(LoanService)
card_svc = service(CardService)
customer_svc = service(CustomerService)
doc_svc = service(DocumentService)

# -- any signed-in user --------------------------------------------------------
me = APIRouter(prefix="/me", tags=["Profile & Notifications"])


@me.get("", response_model=s.ProfileOut)
def profile(user: User = Depends(current_user)):
    return user


@me.put("", response_model=s.ProfileOut)
def update_profile(body: s.ProfileIn, user: User = Depends(current_user),
                   svc: CustomerService = Depends(customer_svc)):
    return svc.update_profile(user, body.full_name, body.phone, body.address)


@me.get("/notifications", response_model=list[s.NotificationOut])
def notifications(user: User = Depends(current_user),
                  svc: CustomerService = Depends(customer_svc)):
    return svc.notifier.list_for(user.id)


@me.post("/notifications/read", response_model=s.Message)
def read_notifications(user: User = Depends(current_user),
                       svc: CustomerService = Depends(customer_svc)):
    svc.notifier.mark_all_read(user.id)
    return {"message": "Marked as read"}


# -- customer banking ----------------------------------------------------------
router = APIRouter(dependencies=[Depends(customer_only)])


@router.get("/dashboard", response_model=s.CustomerDashboardOut, tags=["Dashboard"])
def dashboard(user: Customer = Depends(customer_only),
              svc: DashboardService = Depends(service(DashboardService))):
    return svc.customer(user)


@router.post("/kyc", response_model=s.ProfileOut, tags=["KYC"])
def submit_kyc(body: s.KycIn, user: Customer = Depends(customer_only),
               svc: CustomerService = Depends(customer_svc)):
    return svc.submit_kyc(user, body.dob, body.address, body.national_id)


@router.get("/documents", response_model=list[s.DocumentOut], tags=["KYC"])
def documents(user: Customer = Depends(customer_only), svc: DocumentService = Depends(doc_svc)):
    return svc.list_for(user.id)


@router.post("/documents", response_model=s.DocumentOut, status_code=201, tags=["KYC"])
def upload(kind: str = Form(), loan_id: int | None = Form(default=None),
           file: UploadFile = File(), user: Customer = Depends(customer_only),
           svc: DocumentService = Depends(doc_svc)):
    data = file.file.read(get_settings().MAX_UPLOAD_BYTES + 1)
    return svc.upload(user.id, kind, file.filename or "document", data, loan_id)


@router.get("/accounts", response_model=list[s.AccountOut], tags=["Accounts"])
def list_accounts(user: Customer = Depends(customer_only),
                  svc: AccountService = Depends(accounts_svc)):
    return svc.list_for(user.id)


@router.post("/accounts", response_model=s.AccountOut, status_code=201, tags=["Accounts"])
def open_account(body: s.AccountIn, user: Customer = Depends(customer_only),
                 svc: AccountService = Depends(accounts_svc)):
    return svc.request_account(user, body.account_type)


@router.post("/accounts/fixed-deposit", response_model=s.AccountOut, status_code=201,
             tags=["Accounts"])
def open_fd(body: s.FixedDepositIn, user: Customer = Depends(customer_only),
            svc: AccountService = Depends(accounts_svc)):
    return svc.open_fixed_deposit(user, body.source_account_id, body.amount, body.term_months)


@router.get("/accounts/{account_id}", response_model=s.AccountOut, tags=["Accounts"])
def account(account_id: int, user: Customer = Depends(customer_only),
            svc: AccountService = Depends(accounts_svc)):
    return svc.get_for(account_id, user.id)


@router.post("/accounts/{account_id}/close", response_model=s.AccountOut, tags=["Accounts"])
def close_account(account_id: int, user: Customer = Depends(customer_only),
                  svc: AccountService = Depends(accounts_svc)):
    return svc.close(user, account_id)


@router.get("/transactions", response_model=s.Page[s.TransactionOut], tags=["Transactions"])
def transactions(page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
                 account_id: int | None = None, type: TxnType | None = None,
                 status: TxnStatus | None = None, search: str | None = Query(None, max_length=50),
                 user: Customer = Depends(customer_only),
                 svc: TransactionService = Depends(txn_svc)):
    items, total = svc.history(user.id, page, size, account_id, type, status, search)
    return {"items": items, "total": total, "page": page, "size": size}


@router.post("/transactions/deposit", response_model=s.TransactionOut, status_code=201,
             tags=["Transactions"])
def deposit(body: s.AmountIn, user: Customer = Depends(customer_only),
            key: str | None = Depends(idempotency_key),
            svc: TransactionService = Depends(txn_svc)):
    return svc.deposit(user, body.account_id, body.amount, key)


@router.post("/transactions/withdraw", response_model=s.TransactionOut, status_code=201,
             tags=["Transactions"])
def withdraw(body: s.AmountIn, user: Customer = Depends(customer_only),
             key: str | None = Depends(idempotency_key),
             svc: TransactionService = Depends(txn_svc)):
    return svc.withdraw(user, body.account_id, body.amount, key)


@router.post("/transactions/transfer", response_model=s.TransactionOut, status_code=201,
             tags=["Transactions"])
def transfer(body: s.TransferIn, user: Customer = Depends(customer_only),
             key: str | None = Depends(idempotency_key),
             svc: TransactionService = Depends(txn_svc)):
    return svc.transfer(user, body.source_account_id, body.amount, body.description,
                        body.beneficiary_id, body.destination_account_id, key)


@router.get("/scheduled-transfers", response_model=list[s.ScheduleOut], tags=["Transactions"])
def schedules(user: Customer = Depends(customer_only),
              svc: TransactionService = Depends(txn_svc)):
    from app.models import ScheduledTransfer
    return svc.schedules.list(ScheduledTransfer.customer_id == user.id)


@router.post("/scheduled-transfers", response_model=s.ScheduleOut, status_code=201,
             tags=["Transactions"])
def schedule(body: s.ScheduleIn, user: Customer = Depends(customer_only),
             svc: TransactionService = Depends(txn_svc)):
    return svc.schedule(user, body.source_account_id, body.beneficiary_id, body.amount,
                        body.frequency, body.start_at, body.runs, body.description)


@router.delete("/scheduled-transfers/{schedule_id}", response_model=s.Message,
               tags=["Transactions"])
def cancel_schedule(schedule_id: int, user: Customer = Depends(customer_only),
                    svc: TransactionService = Depends(txn_svc)):
    svc.cancel_schedule(user.id, schedule_id)
    return {"message": "Schedule cancelled"}


@router.get("/beneficiaries", response_model=list[s.BeneficiaryOut], tags=["Beneficiaries"])
def beneficiaries(user: Customer = Depends(customer_only),
                  svc: BeneficiaryService = Depends(ben_svc)):
    return svc.list_for(user.id)


@router.post("/beneficiaries", response_model=s.BeneficiaryOut, status_code=201,
             tags=["Beneficiaries"])
def add_beneficiary(body: s.BeneficiaryIn, user: Customer = Depends(customer_only),
                    svc: BeneficiaryService = Depends(ben_svc)):
    return svc.add(user, body.model_dump())


@router.put("/beneficiaries/{beneficiary_id}", response_model=s.BeneficiaryOut,
            tags=["Beneficiaries"])
def update_beneficiary(beneficiary_id: int, body: s.BeneficiaryIn,
                       user: Customer = Depends(customer_only),
                       svc: BeneficiaryService = Depends(ben_svc)):
    return svc.update(user, beneficiary_id, body.model_dump())


@router.delete("/beneficiaries/{beneficiary_id}", response_model=s.Message,
               tags=["Beneficiaries"])
def delete_beneficiary(beneficiary_id: int, user: Customer = Depends(customer_only),
                       svc: BeneficiaryService = Depends(ben_svc)):
    svc.remove(user, beneficiary_id)
    return {"message": "Beneficiary removed"}


@router.get("/loans", response_model=list[s.LoanOut], tags=["Loans"])
def loans(user: Customer = Depends(customer_only), svc: LoanService = Depends(loan_svc)):
    return svc.list_for(user.id)


@router.post("/loans", response_model=s.LoanOut, status_code=201, tags=["Loans"])
def apply_loan(body: s.LoanIn, user: Customer = Depends(customer_only),
               svc: LoanService = Depends(loan_svc)):
    return svc.apply(user, body.loan_type, body.principal, body.tenure_months, body.account_id,
                     body.purpose, body.monthly_income)


@router.get("/loans/{loan_id}/schedule", response_model=list[s.InstallmentOut], tags=["Loans"])
def loan_schedule(loan_id: int, user: Customer = Depends(customer_only),
                  svc: LoanService = Depends(loan_svc)):
    return svc.repo.require_owned(loan_id, user.id).schedule()


@router.post("/loans/{loan_id}/pay", response_model=s.LoanOut, tags=["Loans"])
def pay_emi(loan_id: int, body: s.PayEmiIn, user: Customer = Depends(customer_only),
            svc: LoanService = Depends(loan_svc)):
    return svc.pay_emi(user, loan_id, body.account_id)


@router.get("/cards", response_model=list[s.CardOut], tags=["Cards"])
def cards(user: Customer = Depends(customer_only), svc: CardService = Depends(card_svc)):
    return svc.list_for(user.id)


@router.post("/cards", response_model=s.CardOut, status_code=201, tags=["Cards"])
def request_card(body: s.CardIn, user: Customer = Depends(customer_only),
                 svc: CardService = Depends(card_svc)):
    return svc.request(user, body.card_type, body.account_id)


@router.post("/cards/{card_id}/block", response_model=s.CardOut, tags=["Cards"])
def block_card(card_id: int, body: s.BlockIn, user: Customer = Depends(customer_only),
               svc: CardService = Depends(card_svc)):
    return svc.set_blocked(card_id, user.id, True, body.reason)


@router.post("/cards/{card_id}/unblock", response_model=s.CardOut, tags=["Cards"])
def unblock_card(card_id: int, user: Customer = Depends(customer_only),
                 svc: CardService = Depends(card_svc)):
    return svc.set_blocked(card_id, user.id, False)


@router.get("/cards/{card_id}/transactions", response_model=list[s.TransactionOut],
            tags=["Cards"])
def card_transactions(card_id: int, user: Customer = Depends(customer_only),
                      svc: CardService = Depends(card_svc)):
    return svc.transactions(user.id, card_id)


@router.post("/cards/{card_id}/purchase", response_model=s.TransactionOut, tags=["Cards"])
def purchase(card_id: int, body: s.PurchaseIn, user: Customer = Depends(customer_only),
             svc: CardService = Depends(card_svc)):
    return svc.purchase(user, card_id, body.amount, body.merchant)


@router.post("/cards/{card_id}/pay", response_model=s.CardOut, tags=["Cards"])
def pay_card(card_id: int, body: s.AmountIn, user: Customer = Depends(customer_only),
             svc: CardService = Depends(card_svc)):
    return svc.pay_bill(user, card_id, body.account_id, body.amount)


@router.get("/statements/{account_id}", tags=["Statements"])
def statement(account_id: int, start: date, end: date,
              format: Literal["pdf", "csv"] = "pdf", user: Customer = Depends(customer_only),
              svc: StatementService = Depends(service(StatementService))):
    data = svc.build(user, account_id, start, end)
    exporter = EXPORTERS[format]()
    name = f"statement-{data.account_number[-4:]}-{start}-{end}.{exporter.extension}"
    return Response(exporter.export(data), media_type=exporter.media_type,
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/tickets", response_model=list[s.TicketOut], tags=["Support"])
def my_tickets(user: Customer = Depends(customer_only),
               svc: CustomerService = Depends(customer_svc)):
    from app.models import Ticket
    return svc.tickets.list(Ticket.customer_id == user.id)


@router.post("/tickets", response_model=s.TicketOut, status_code=201, tags=["Support"])
def open_ticket(body: s.TicketIn, user: Customer = Depends(customer_only),
                svc: CustomerService = Depends(customer_svc)):
    return svc.open_ticket(body.subject, body.message, customer=user)
