import uuid
from dataclasses import dataclass
from datetime import timedelta

import jwt
import pyotp

from app.auth.otp import OtpService
from app.core.config import get_settings
from app.core.exceptions import (AuthenticationError, BusinessRuleError, ConflictError,
                                 PermissionDenied)
from app.core.redis import get_redis
from app.core.security import (CsrfProtector, FieldCipher, PasswordHasher, TokenManager, utcnow)
from app.models import Customer, User, UserSession
from app.models.enums import NotificationCategory
from app.repositories.repositories import SessionRepository, UserRepository
from app.services.base import BaseService

BAD_CREDENTIALS = "Incorrect email or password"


@dataclass
class TokenBundle:
    access_token: str
    refresh_token: str
    csrf_token: str
    user: User


class AuthService(BaseService):
    def __init__(self, db, ctx=None):
        super().__init__(db, ctx)
        self.users = UserRepository(db)
        self.sessions = SessionRepository(db)
        self.otp = OtpService()
        self.settings = get_settings()

    # -- registration and verification -------------------------------------
    def register(self, full_name: str, email: str, phone: str, password: str) -> None:
        email = email.lower()
        if self.users.exists_email_or_phone(email, phone):
            raise ConflictError("An account with this email or phone already exists")
        user = self.users.add(Customer(full_name=full_name, email=email, phone=phone,
                                       password_hash=PasswordHasher.hash(password)))
        self.audit.record(user.id, "user.registered", "user", user.id)
        self.commit()
        self.otp.send(user, "verify_email")

    def verify_email(self, email: str, code: str) -> None:
        user = self.users.by_email(email)
        self.otp.verify(user, "verify_email", code)
        user.email_verified = True
        self.audit.record(user.id, "user.email_verified", "user", user.id)
        self.commit()

    def resend_verification(self, email: str) -> None:
        user = self.users.by_email(email)
        if user and not user.email_verified:
            self.otp.send(user, "verify_email")

    # -- login ---------------------------------------------------------------
    def login(self, email: str, password: str) -> TokenBundle | str:
        """Returns tokens, or a short-lived MFA token when a second factor is required."""
        user = self.users.by_email(email)
        if user is None:
            PasswordHasher.hash(password)  # keep timing similar for unknown emails
            raise AuthenticationError(BAD_CREDENTIALS)
        self._ensure_not_locked(user)
        if not PasswordHasher.verify(password, user.password_hash):
            self._register_failure(user)
            raise AuthenticationError(BAD_CREDENTIALS)
        if not user.is_active:
            raise PermissionDenied("This account has been disabled")
        if not user.email_verified:
            self.otp.send(user, "verify_email")
            raise PermissionDenied("Email not verified. We have sent you a new code.")
        if user.totp_enabled:
            return self._mfa_token(user)
        return self._open_session(user)

    def login_second_factor(self, mfa_token: str, code: str) -> TokenBundle:
        s = self.settings
        try:
            data = jwt.decode(mfa_token, s.JWT_SECRET, algorithms=[s.JWT_ALGORITHM])
            if data.get("type") != "mfa":
                raise AuthenticationError("Invalid token")
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Login expired, please sign in again") from exc
        user = self.users.require(int(data["sub"]))
        self._ensure_not_locked(user)
        if not user.is_active:
            raise PermissionDenied("This account has been disabled")
        self._check_totp(user, code)
        return self._open_session(user)

    # -- session lifecycle ---------------------------------------------------
    def refresh(self, refresh_token: str | None, csrf_cookie: str | None,
                csrf_header: str | None) -> TokenBundle:
        if not refresh_token:
            raise AuthenticationError("Not signed in")
        digest = TokenManager.digest(refresh_token)
        session = self.sessions.by_refresh_hash(digest)
        if session is None:
            raise AuthenticationError("Session not found")
        if not CsrfProtector.verify(session.id, csrf_cookie, csrf_header):
            raise PermissionDenied("CSRF check failed")
        if session.revoked_at or session.expires_at < utcnow() or not session.user.is_active:
            raise AuthenticationError("Session expired")
        if session.previous_refresh_hash == digest:
            # A rotated token came back: assume it was stolen and end the session.
            session.revoked_at = utcnow()
            self._security_alert(session.user, "Your session was ended",
                                 "A reused sign-in token was detected. Please sign in again.")
            self.audit.record(session.user_id, "auth.refresh_reuse", "session", session.id)
            self.commit()
            raise AuthenticationError("Session expired")
        new_refresh = TokenManager.new_refresh()
        session.previous_refresh_hash = session.refresh_hash
        session.refresh_hash = TokenManager.digest(new_refresh)
        self.commit()
        return self._bundle(session.user, session.id, new_refresh)

    def logout(self, user: User, session_id: str) -> None:
        session = self.sessions.get(session_id)
        if session and session.user_id == user.id:
            session.revoked_at = utcnow()
            self.audit.record(user.id, "auth.logout", "session", session_id)
            self.commit()

    def active_sessions(self, user_id: int) -> list[UserSession]:
        return self.sessions.list(UserSession.user_id == user_id, UserSession.revoked_at.is_(None),
                                  UserSession.expires_at > utcnow(),
                                  order_by=UserSession.created_at.desc())

    # -- passwords -------------------------------------------------------------
    def forgot_password(self, email: str) -> None:
        user = self.users.by_email(email)
        if user and user.is_active:
            self.otp.send(user, "reset_password")

    def reset_password(self, email: str, code: str, new_password: str) -> None:
        user = self.users.by_email(email)
        self.otp.verify(user, "reset_password", code)
        user.password_hash = PasswordHasher.hash(new_password)
        user.failed_logins, user.locked_until = 0, None
        user.email_verified = True
        self.sessions.revoke_all(user.id, utcnow())
        self._security_alert(user, "Password reset", "Your password was reset.")
        self.audit.record(user.id, "auth.password_reset", "user", user.id)
        self.commit()

    def change_password(self, user: User, session_id: str, current: str, new: str) -> None:
        if not PasswordHasher.verify(current, user.password_hash):
            raise BusinessRuleError("Current password is incorrect")
        user.password_hash = PasswordHasher.hash(new)
        self.sessions.revoke_all(user.id, utcnow(), except_id=session_id)
        self._security_alert(user, "Password changed", "Your password was changed.")
        self.audit.record(user.id, "auth.password_changed", "user", user.id)
        self.commit()

    # -- two-factor --------------------------------------------------------------
    def setup_totp(self, user: User) -> dict:
        if user.totp_enabled:
            raise ConflictError("Two-factor authentication is already enabled")
        secret = pyotp.random_base32()
        user.totp_secret_enc = FieldCipher.encrypt(secret)
        self.commit()
        uri = pyotp.TOTP(secret).provisioning_uri(user.email, issuer_name=self.bank.name)
        return {"secret": secret, "uri": uri}

    def set_totp(self, user: User, code: str, enabled: bool) -> None:
        if not user.totp_secret_enc:
            raise BusinessRuleError("Start two-factor setup first")
        self._ensure_not_locked(user)
        self._check_totp(user, code)
        user.totp_enabled = enabled
        if not enabled:
            user.totp_secret_enc = None
        word = "enabled" if enabled else "disabled"
        self._security_alert(user, f"Two-factor {word}", f"Two-factor authentication was {word}.")
        self.audit.record(user.id, f"auth.2fa_{word}", "user", user.id)
        self.commit()

    # -- internals ---------------------------------------------------------------
    def _check_totp(self, user: User, code: str) -> None:
        secret = FieldCipher.decrypt(user.totp_secret_enc)
        fresh = pyotp.TOTP(secret).verify(code, valid_window=1) and get_redis().set(
            f"totp_used:{user.id}:{code}", 1, nx=True, ex=90)
        if not fresh:
            self._register_failure(user)
            raise AuthenticationError("Invalid authentication code")

    def _ensure_not_locked(self, user: User) -> None:
        if user.locked_until and user.locked_until > utcnow():
            raise AuthenticationError("Too many failed attempts. Try again later.")

    def _register_failure(self, user: User) -> None:
        user.failed_logins += 1
        if user.failed_logins >= self.settings.MAX_FAILED_LOGINS:
            user.locked_until = utcnow() + timedelta(minutes=self.settings.LOCKOUT_MINUTES)
            user.failed_logins = 0
            self._security_alert(user, "Sign-in locked",
                                 "Repeated failed sign-in attempts locked your login temporarily.")
        self.audit.record(user.id, "auth.failed", "user", user.id)
        self.commit()

    def _security_alert(self, user: User, title: str, message: str) -> None:
        self.notifier.notify(user, NotificationCategory.SECURITY, title, message)

    def _mfa_token(self, user: User) -> str:
        s = self.settings
        return jwt.encode({"sub": str(user.id), "type": "mfa",
                           "exp": utcnow() + timedelta(minutes=5)},
                          s.JWT_SECRET, algorithm=s.JWT_ALGORITHM)

    def _open_session(self, user: User) -> TokenBundle:
        user.failed_logins, user.locked_until = 0, None
        device = TokenManager.digest(f"{self.ctx.device_id}|{self.ctx.user_agent}")
        had_sessions = self.sessions.one(UserSession.user_id == user.id) is not None
        new_device = had_sessions and not self.sessions.known_device(user.id, device)
        refresh = TokenManager.new_refresh()
        session = self.sessions.add(UserSession(
            id=str(uuid.uuid4()), user_id=user.id, refresh_hash=TokenManager.digest(refresh),
            device_hash=device, user_agent=self.ctx.user_agent[:300], ip_address=self.ctx.ip,
            expires_at=utcnow() + timedelta(days=self.settings.REFRESH_TOKEN_DAYS)))
        self.notifier.notify(user, NotificationCategory.LOGIN, "New sign-in",
                             f"Sign-in to your account from {self.ctx.ip}.")
        if new_device:
            self._security_alert(user, "New device",
                                 f"A new device signed in from {self.ctx.ip}. "
                                 "If this was not you, change your password.")
        self.audit.record(user.id, "auth.login", "session", session.id, new_device=new_device)
        self.commit()
        return self._bundle(user, session.id, refresh)

    def _bundle(self, user: User, session_id: str, refresh: str) -> TokenBundle:
        return TokenBundle(TokenManager.create_access(user.id, user.role.value, session_id),
                           refresh, CsrfProtector.issue(session_id), user)
