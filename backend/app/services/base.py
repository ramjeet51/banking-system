from sqlalchemy.orm import Session

from app.notifications.service import NotificationService
from app.services.audit import AuditService
from app.services.bank import Bank
from app.services.context import RequestContext


class BaseService:
    """Shared collaborators. Each public write method is one unit of work ending in commit()."""

    def __init__(self, db: Session, ctx: RequestContext | None = None):
        self.db = db
        self.ctx = ctx or RequestContext(ip="system")
        self.bank = Bank(db)
        self.audit = AuditService(db, self.ctx)
        self.notifier = NotificationService(db)

    def commit(self) -> None:
        self.db.commit()
