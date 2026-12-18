from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, PermissionDenied
from app.core.security import TokenManager, utcnow
from app.database.session import get_db
from app.models import User, UserSession
from app.services.context import RequestContext

bearer = HTTPBearer(auto_error=False)


def client_ip(request: Request) -> str:
    if get_settings().TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("x-real-ip")
        if forwarded:
            return forwarded[:45]
    return request.client.host if request.client else "unknown"


def request_context(request: Request) -> RequestContext:
    return RequestContext(ip=client_ip(request),
                          user_agent=request.headers.get("user-agent", "unknown")[:300],
                          device_id=request.headers.get("x-device-id", "")[:80])


class Principal:
    def __init__(self, user: User, session_id: str):
        self.user, self.session_id = user, session_id


def current_principal(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                      db: Session = Depends(get_db)) -> Principal:
    if credentials is None:
        raise AuthenticationError("Authentication required")
    data = TokenManager.decode_access(credentials.credentials)
    session = db.get(UserSession, data["sid"])
    if (session is None or session.revoked_at or session.expires_at < utcnow()
            or str(session.user_id) != data["sub"] or not session.user.is_active):
        raise AuthenticationError("Session expired")
    return Principal(session.user, session.id)


def current_user(principal: Principal = Depends(current_principal)) -> User:
    return principal.user


def require(permission: str):
    """RBAC guard: the role's polymorphic permissions() decides, not the token claim."""

    def guard(user: User = Depends(current_user)) -> User:
        if not user.can(permission):
            raise PermissionDenied("You do not have access to this resource")
        return user

    return guard


customer_only = require("banking:use")
staff_only = require("staff:review")
admin_only = require("admin:manage")
