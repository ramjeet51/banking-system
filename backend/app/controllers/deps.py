"""Dependency injection: services are built per request from the DB session and context."""
from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.auth.dependencies import request_context
from app.database.session import get_db
from app.services.context import RequestContext


def service(cls):
    def factory(db: Session = Depends(get_db), ctx: RequestContext = Depends(request_context)):
        return cls(db, ctx)

    return factory


def idempotency_key(value: str | None = Header(default=None, alias="Idempotency-Key",
                                               min_length=8, max_length=64,
                                               pattern=r"^[A-Za-z0-9_-]+$")) -> str | None:
    return value
