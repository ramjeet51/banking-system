from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache
def get_engine():
    s = get_settings()
    return create_engine(s.DATABASE_URL, pool_pre_ping=True,
                         pool_size=s.DB_POOL_SIZE, max_overflow=s.DB_MAX_OVERFLOW)


@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    factory = sessionmaker(bind=get_engine(), expire_on_commit=False)

    @event.listens_for(factory, "after_commit")
    def _dispatch(session: Session) -> None:
        # Outbound messages are queued only once the database change is durable.
        from app.notifications.queue import enqueue_delivery
        for job in session.info.pop("outbox", []):
            enqueue_delivery(job)

    @event.listens_for(factory, "after_rollback")
    def _discard(session: Session) -> None:
        session.info.pop("outbox", None)

    return factory


def get_db() -> Iterator[Session]:
    with get_sessionmaker()() as session:
        yield session
