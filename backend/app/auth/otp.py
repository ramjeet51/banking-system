import secrets

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError
from app.core.redis import get_redis
from app.core.security import TokenManager
from app.models import User
from app.notifications.queue import enqueue_delivery


class OtpService:
    """Single-use, expiring, attempt-limited one-time codes held in Redis."""

    def __init__(self):
        self.redis = get_redis()
        self.settings = get_settings()

    def send(self, user: User, purpose: str) -> None:
        # Cap new codes per user, otherwise requesting fresh codes resets the attempt limit.
        counter = f"otp_sends:{purpose}:{user.id}"
        pipe = self.redis.pipeline()
        pipe.set(counter, 0, ex=3600, nx=True)
        pipe.incr(counter)
        if pipe.execute()[1] > self.settings.OTP_MAX_SENDS_PER_HOUR:
            return  # silently, so responses do not reveal whether an email exists
        length = self.settings.OTP_LENGTH
        code = str(secrets.randbelow(10**length)).zfill(length)
        key = self._key(user.id, purpose)
        pipe = self.redis.pipeline()
        pipe.delete(key)
        pipe.hset(key, mapping={"digest": TokenManager.digest(code), "attempts": 0})
        pipe.expire(key, self.settings.OTP_TTL_SECONDS)
        pipe.execute()
        body = (f"Your {self.settings.BANK_NAME} code is {code}. "
                f"It expires in {self.settings.OTP_TTL_SECONDS // 60} minutes. Never share it.")
        enqueue_delivery({"channel": "email", "to": user.email,
                          "subject": "Your verification code", "body": body})

    def verify(self, user: User | None, purpose: str, code: str) -> None:
        error = AuthenticationError("Invalid or expired code")
        if user is None:
            raise error
        key = self._key(user.id, purpose)
        stored = self.redis.hget(key, "digest")
        if stored is None:
            raise error
        if self.redis.hincrby(key, "attempts", 1) > self.settings.OTP_MAX_ATTEMPTS:
            self.redis.delete(key)
            raise error
        if not secrets.compare_digest(stored, TokenManager.digest(code)):
            raise error
        if not self.redis.delete(key):  # someone else consumed it first
            raise error

    @staticmethod
    def _key(user_id: int, purpose: str) -> str:
        return f"otp:{purpose}:{user_id}"
