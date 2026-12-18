from fastapi import APIRouter, Depends

from app.controllers.deps import service
from app.core.config import get_settings
from app.schemas import schemas as s
from app.services.customers import CustomerService
from app.services.loans import LoanService

router = APIRouter(prefix="/public", tags=["Public"])


@router.post("/contact", response_model=s.Message, status_code=201)
def contact(body: s.ContactIn, svc: CustomerService = Depends(service(CustomerService))):
    svc.open_ticket(body.subject, body.message, email=body.email)
    return {"message": "Thanks. Our team will reply by email."}


@router.post("/emi", response_model=s.LoanQuoteOut)
def emi(body: s.LoanQuoteIn, svc: LoanService = Depends(service(LoanService))):
    return svc.quote(body.loan_type, body.principal, body.tenure_months)


@router.get("/info")
def info(svc: LoanService = Depends(service(LoanService))) -> dict:
    cfg = get_settings()
    return {"bank": cfg.BANK_NAME, "ifsc": cfg.BANK_IFSC, "currency": cfg.CURRENCY,
            "fd_rate": str(svc.bank.policy("FD_ANNUAL_RATE")),
            "transfer_fee": str(svc.bank.policy("EXTERNAL_TRANSFER_FEE"))}
