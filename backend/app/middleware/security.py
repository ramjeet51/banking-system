import logging
import time

from redis import RedisError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.auth.dependencies import client_ip
from app.core.config import get_settings
from app.core.redis import get_redis

log = logging.getLogger("security")
SENSITIVE = ("/auth/login", "/auth/register", "/auth/forgot-password", "/auth/reset-password",
             "/auth/verify-email", "/auth/resend-code", "/auth/2fa", "/public/contact")


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Fixed one-minute window per client IP; stricter for credential endpoints."""

    async def dispatch(self, request, call_next):
        cfg = get_settings()
        path = request.url.path
        if path.endswith("/health"):
            return await call_next(request)
        sensitive = any(part in path for part in SENSITIVE)
        limit = cfg.AUTH_RATE_LIMIT_PER_MINUTE if sensitive else cfg.RATE_LIMIT_PER_MINUTE
        key = f"rate:{'auth' if sensitive else 'api'}:{client_ip(request)}:{int(time.time() // 60)}"
        try:
            pipe = get_redis().pipeline()
            pipe.incr(key)
            pipe.expire(key, 90)
            count = pipe.execute()[0]
        except RedisError:
            log.exception("rate limiter unavailable")
            if sensitive:  # fail closed where brute force matters
                return JSONResponse({"code": "unavailable", "message": "Try again shortly"}, 503)
            count = 0
        if count > limit:
            return JSONResponse({"code": "rate_limited", "message": "Too many requests"}, 429,
                                headers={"Retry-After": "60"})
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        headers = response.headers
        headers["X-Content-Type-Options"] = "nosniff"
        headers["X-Frame-Options"] = "DENY"
        headers["Referrer-Policy"] = "no-referrer"
        headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        headers["Cache-Control"] = "no-store"
        if not request.url.path.endswith(("/docs", "/redoc")):
            headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        if get_settings().COOKIE_SECURE:
            headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response
