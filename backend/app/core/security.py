import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from cryptography.fernet import Fernet, MultiFernet

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PasswordHasher:
    @staticmethod
    def hash(password: str) -> str:
        rounds = get_settings().BCRYPT_ROUNDS
        return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds)).decode()

    @staticmethod
    def verify(password: str, hashed: str) -> bool:
        try:
            return bcrypt.checkpw(password.encode(), hashed.encode())
        except ValueError:
            return False


class TokenManager:
    @staticmethod
    def create_access(user_id: int, role: str, session_id: str) -> str:
        s = get_settings()
        now = utcnow()
        payload = {"sub": str(user_id), "role": role, "sid": session_id, "type": "access",
                   "iat": now, "exp": now + timedelta(minutes=s.ACCESS_TOKEN_MINUTES)}
        return jwt.encode(payload, s.JWT_SECRET, algorithm=s.JWT_ALGORITHM)

    @staticmethod
    def decode_access(token: str) -> dict:
        s = get_settings()
        try:
            data = jwt.decode(token, s.JWT_SECRET, algorithms=[s.JWT_ALGORITHM],
                              options={"require": ["exp", "sub", "sid"]})
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Invalid or expired token") from exc
        if data.get("type") != "access":
            raise AuthenticationError("Invalid token type")
        return data

    @staticmethod
    def new_refresh() -> str:
        return secrets.token_urlsafe(48)

    @staticmethod
    def digest(value: str) -> str:
        return hashlib.sha256(value.encode()).hexdigest()


class CsrfProtector:
    """Signed double-submit token bound to a login session."""

    @staticmethod
    def issue(session_id: str) -> str:
        nonce = secrets.token_urlsafe(16)
        return f"{nonce}.{CsrfProtector._sign(session_id, nonce)}"

    @staticmethod
    def verify(session_id: str, cookie: str | None, header: str | None) -> bool:
        if not cookie or not header or not hmac.compare_digest(cookie.encode(), header.encode()):
            return False
        nonce, _, signature = cookie.partition(".")
        return hmac.compare_digest(signature.encode(), CsrfProtector._sign(session_id, nonce).encode())

    @staticmethod
    def _sign(session_id: str, nonce: str) -> str:
        key = get_settings().CSRF_SECRET.encode()
        return hmac.new(key, f"{session_id}:{nonce}".encode(), hashlib.sha256).hexdigest()


class FieldCipher:
    """Authenticated encryption for sensitive columns and files. Supports key rotation."""

    @staticmethod
    def _fernet() -> MultiFernet:
        keys = get_settings().FIELD_ENCRYPTION_KEYS.split(",")
        return MultiFernet([Fernet(k.strip()) for k in keys if k.strip()])

    @classmethod
    def encrypt(cls, value: str) -> str:
        return cls._fernet().encrypt(value.encode()).decode()

    @classmethod
    def decrypt(cls, value: str) -> str:
        return cls._fernet().decrypt(value.encode()).decode()

    @classmethod
    def encrypt_bytes(cls, data: bytes) -> bytes:
        return cls._fernet().encrypt(data)

    @classmethod
    def decrypt_bytes(cls, data: bytes) -> bytes:
        return cls._fernet().decrypt(data)
