import csv
import io
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import or_, select

from app.auth.dependencies import admin_only
from app.controllers.deps import service
from app.core.exceptions import BusinessRuleError
from app.models import Account, AuditLog, FraudAlert, Transaction, User
from app.models.enums import AccountStatus, Role, TxnStatus
from app.repositories.repositories import (AuditRepository, FraudRepository,
                                           TransactionRepository)
from app.schemas import schemas as s
from app.services.accounts import AccountService
from app.services.admin import AdminService
from app.services.dashboard import DashboardService
from app.services.statements import CsvExporter

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(admin_only)])
admin_svc = service(AdminService)


@router.get("/dashboard", response_model=s.AdminDashboardOut)
def dashboard(days: int = Query(14, ge=1, le=90),
              svc: DashboardService = Depends(service(DashboardService))):
    return svc.admin(days)


@router.get("/users", response_model=s.Page[s.ProfileOut])
def users(role: Role | None = None, search: str | None = Query(None, max_length=50),
          page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
          svc: AdminService = Depends(admin_svc)):
    stmt = select(User).order_by(User.id.desc())
    if role:
        stmt = stmt.where(User.role == role)
    if search:
        stmt = stmt.where(or_(User.full_name.icontains(search, autoescape=True),
                              User.email.icontains(search, autoescape=True)))
    items, total = svc.users.paginate(stmt, page, size)
    return {"items": items, "total": total, "page": page, "size": size}


@router.post("/employees", response_model=s.UserOut, status_code=201)
def create_employee(body: s.EmployeeIn, admin: User = Depends(admin_only),
                    svc: AdminService = Depends(admin_svc)):
    return svc.create_employee(admin.id, body.full_name, body.email, body.phone, body.password)


@router.post("/users/{user_id}/active", response_model=s.UserOut)
def set_active(user_id: int, body: s.ActiveIn, admin: User = Depends(admin_only),
               svc: AdminService = Depends(admin_svc)):
    return svc.set_active(admin.id, user_id, body.active)


@router.get("/accounts", response_model=list[s.AccountOut])
def accounts(status: AccountStatus | None = None, number: str | None = None,
             svc: AccountService = Depends(service(AccountService))):
    filters = []
    if status:
        filters.append(Account.status == status)
    if number:
        filters.append(Account.account_number.contains(number, autoescape=True))
    return svc.repo.list(*filters)


@router.post("/accounts/{account_id}/{action}", response_model=s.AccountOut)
def account_action(account_id: int,
                   action: Literal["freeze", "unfreeze", "block", "unblock"], body: s.BlockIn,
                   admin: User = Depends(admin_only),
                   svc: AccountService = Depends(service(AccountService))):
    return svc.change_status(admin.id, account_id, action, body.reason)


@router.get("/transactions", response_model=s.Page[s.TransactionOut])
def transactions(status: TxnStatus | None = None, page: int = Query(1, ge=1),
                 size: int = Query(25, ge=1, le=100), svc: AdminService = Depends(admin_svc)):
    stmt = select(Transaction).order_by(Transaction.id.desc())
    if status:
        stmt = stmt.where(Transaction.status == status)
    items, total = TransactionRepository(svc.db).paginate(stmt, page, size)
    return {"items": items, "total": total, "page": page, "size": size}


@router.get("/audit-logs", response_model=s.Page[s.AuditOut])
def audit_logs(action: str | None = Query(None, max_length=80), page: int = Query(1, ge=1),
               size: int = Query(25, ge=1, le=100), svc: AdminService = Depends(admin_svc)):
    stmt = select(AuditLog).order_by(AuditLog.id.desc())
    if action:
        stmt = stmt.where(AuditLog.action.contains(action, autoescape=True))
    items, total = AuditRepository(svc.db).paginate(stmt, page, size)
    return {"items": items, "total": total, "page": page, "size": size}


@router.get("/fraud-alerts", response_model=list[s.FraudOut])
def fraud_alerts(resolved: bool = False, svc: AdminService = Depends(admin_svc)):
    return FraudRepository(svc.db).list(FraudAlert.resolved.is_(resolved))


@router.post("/fraud-alerts/{alert_id}/resolve", response_model=s.FraudOut)
def resolve(alert_id: int, admin: User = Depends(admin_only),
            svc: AdminService = Depends(admin_svc)):
    return svc.resolve_alert(admin.id, alert_id)


@router.get("/settings")
def settings(svc: AdminService = Depends(admin_svc)) -> dict[str, str]:
    return {k: str(v) for k, v in svc.bank.all_policies().items()}


@router.put("/settings/{key}", response_model=s.Message)
def update_setting(key: str, body: s.SettingIn, admin: User = Depends(admin_only),
                   svc: AdminService = Depends(admin_svc)):
    svc.update_setting(admin.id, key, body.value)
    return {"message": "Setting saved"}


@router.get("/reports/transactions.csv")
def report(start: date, end: date, admin: User = Depends(admin_only),
           svc: AdminService = Depends(admin_svc)):
    if start > end or (end - start).days > 366:
        raise BusinessRuleError("Choose a valid range of at most one year")
    lower, upper = svc.bank.day_bounds(start, end)
    stmt = select(Transaction).where(
        Transaction.created_at >= lower, Transaction.created_at < upper
    ).order_by(Transaction.id).limit(50000)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Created", "Reference", "Type", "Status", "Amount", "Revenue",
                     "Description"])
    for t in svc.db.scalars(stmt):
        writer.writerow([t.created_at.isoformat(), t.reference, t.type.value, t.status.value,
                         t.amount, t.revenue_amount, CsvExporter.safe(t.description)])
    svc.audit.record(admin.id, "report.exported", "report", "transactions",
                     start=str(start), end=str(end))
    svc.commit()
    return Response(buffer.getvalue(), media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="transactions-{start}-{end}.csv"'})
