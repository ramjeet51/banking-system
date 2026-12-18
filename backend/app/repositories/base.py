from __future__ import annotations

from typing import Generic, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError

T = TypeVar("T")


class BaseRepository(Generic[T]):
    model: type[T]

    def __init__(self, db: Session):
        self.db = db

    def add(self, entity: T) -> T:
        self.db.add(entity)
        self.db.flush()
        return entity

    def get(self, entity_id) -> T | None:
        return self.db.get(self.model, entity_id)

    def require(self, entity_id) -> T:
        entity = self.get(entity_id)
        if entity is None:
            raise NotFoundError(f"{self.model.__name__} not found")
        return entity

    def require_owned(self, entity_id, customer_id: int, lock: bool = False) -> T:
        """Fetch a customer's own record. Other people's records look like they do not exist."""
        stmt = select(self.model).where(self.model.id == entity_id,
                                        self.model.customer_id == customer_id)
        if lock:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        entity = self.db.scalar(stmt)
        if entity is None:
            raise NotFoundError(f"{self.model.__name__} not found")
        return entity

    def lock(self, entity_id) -> T:
        entity = self.db.get(self.model, entity_id, with_for_update=True, populate_existing=True)
        if entity is None:
            raise NotFoundError(f"{self.model.__name__} not found")
        return entity

    def list(self, *filters, order_by=None, limit: int = 200) -> list[T]:
        stmt = select(self.model).where(*filters).limit(limit)
        stmt = stmt.order_by(order_by if order_by is not None else self.model.id.desc())
        return list(self.db.scalars(stmt))

    def one(self, *filters) -> T | None:
        return self.db.scalar(select(self.model).where(*filters).limit(1))

    def count(self, *filters) -> int:
        return self.db.scalar(select(func.count()).select_from(self.model).where(*filters))

    def paginate(self, stmt: Select, page: int, size: int) -> tuple[list[T], int]:
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        items = self.db.scalars(stmt.limit(size).offset((page - 1) * size))
        return list(items), total

    def delete(self, entity: T) -> None:
        self.db.delete(entity)
        self.db.flush()
