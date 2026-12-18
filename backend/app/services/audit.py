from sqlalchemy.orm import Session

from app.models import AuditLog
from app.repositories.repositories import AuditRepository
from app.services.context import RequestContext


class AuditService:
    def __init__(self, db: Session, ctx: RequestContext | None = None):
        self.repo = AuditRepository(db)
        self.ctx = ctx or RequestContext(ip="system")

    def record(self, actor_id: int | None, action: str, entity: str, entity_id, **details) -> None:
        self.repo.add(AuditLog(actor_id=actor_id, action=action, entity=entity,
                               entity_id=str(entity_id), ip_address=self.ctx.ip, details=details))
