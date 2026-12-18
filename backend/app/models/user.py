from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, enum_type
from app.models.enums import KycStatus, Role


class User(TimestampMixin, Base):
    """Abstract person with a login. Subclasses (single-table) differ by permissions."""

    __tablename__ = "users"
    __mapper_args__ = {"polymorphic_on": "role", "polymorphic_abstract": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[Role] = mapped_column(enum_type(Role), index=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(default=True)
    email_verified: Mapped[bool] = mapped_column(default=False)
    totp_secret_enc: Mapped[str | None] = mapped_column(Text)
    totp_enabled: Mapped[bool] = mapped_column(default=False)
    failed_logins: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    def permissions(self) -> frozenset[str]:
        return frozenset({"profile:manage"})

    def can(self, permission: str) -> bool:
        return permission in self.permissions()


class Customer(User):
    __mapper_args__ = {"polymorphic_identity": Role.CUSTOMER}

    dob: Mapped[date | None] = mapped_column(Date)
    address: Mapped[str | None] = mapped_column(String(300))
    national_id_enc: Mapped[str | None] = mapped_column(Text)
    national_id_last4: Mapped[str | None] = mapped_column(String(4))
    kyc_status: Mapped[KycStatus | None] = mapped_column(
        enum_type(KycStatus), default=KycStatus.NOT_SUBMITTED)
    kyc_note: Mapped[str | None] = mapped_column(String(300))

    def permissions(self) -> frozenset[str]:
        return super().permissions() | {"banking:use"}


class Employee(User):
    __mapper_args__ = {"polymorphic_identity": Role.EMPLOYEE}

    def permissions(self) -> frozenset[str]:
        return super().permissions() | {"staff:review"}


class Admin(Employee):
    __mapper_args__ = {"polymorphic_identity": Role.ADMIN}

    def permissions(self) -> frozenset[str]:
        return super().permissions() | {"admin:manage"}


class UserSession(TimestampMixin, Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    refresh_hash: Mapped[str] = mapped_column(String(64), unique=True)
    previous_refresh_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    device_hash: Mapped[str] = mapped_column(String(64))
    user_agent: Mapped[str] = mapped_column(String(300))
    ip_address: Mapped[str] = mapped_column(String(45))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()
