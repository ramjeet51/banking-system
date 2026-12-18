from app.core.exceptions import BusinessRuleError, ConflictError
from app.core.security import PasswordHasher, utcnow
from app.models import Employee, FraudAlert, User
from app.models.enums import Role
from app.repositories.repositories import FraudRepository, SessionRepository, UserRepository
from app.services.base import BaseService


class AdminService(BaseService):
    def __init__(self, db, ctx=None):
        super().__init__(db, ctx)
        self.users = UserRepository(db)

    def create_employee(self, admin_id: int, full_name: str, email: str, phone: str,
                        password: str) -> User:
        if self.users.exists_email_or_phone(email, phone):
            raise ConflictError("Email or phone already in use")
        user = self.users.add(Employee(
            full_name=full_name, email=email.lower(), phone=phone, email_verified=True,
            password_hash=PasswordHasher.hash(password)))
        self.audit.record(admin_id, "employee.created", "user", user.id)
        self.commit()
        return user

    def set_active(self, admin_id: int, user_id: int, active: bool) -> User:
        if admin_id == user_id:
            raise BusinessRuleError("You cannot disable your own login")
        user = self.users.require(user_id)
        if user.role == Role.ADMIN:
            raise BusinessRuleError("Administrator logins are managed from the command line")
        user.is_active = active
        if not active:
            SessionRepository(self.db).revoke_all(user.id, utcnow())
        self.audit.record(admin_id, "user.enabled" if active else "user.disabled", "user", user.id)
        self.commit()
        return user

    def resolve_alert(self, admin_id: int, alert_id: int) -> FraudAlert:
        alert = FraudRepository(self.db).require(alert_id)
        alert.resolved, alert.resolved_by = True, admin_id
        self.audit.record(admin_id, "fraud.resolved", "fraud_alert", alert.id)
        self.commit()
        return alert

    def update_setting(self, admin_id: int, key: str, value: str) -> None:
        old = str(self.bank.all_policies().get(key, ""))
        self.bank.set_policy(key, value, admin_id)
        self.audit.record(admin_id, "setting.updated", "setting", key, old=old, new=value)
        self.commit()
