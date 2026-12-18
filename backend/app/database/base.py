from abc import ABCMeta
from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import DateTime, MetaData, Numeric, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.orm.decl_api import DeclarativeAttributeIntercept

NAMING = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class AbstractModelMeta(DeclarativeAttributeIntercept, ABCMeta):
    """Lets ORM models declare real abstract methods."""


class Base(DeclarativeBase, metaclass=AbstractModelMeta):
    metadata = MetaData(naming_convention=NAMING)


MONEY = Numeric(18, 2)
RATE = Numeric(6, 3)
ZERO = Decimal("0.00")


def enum_type(cls: type[Enum]) -> SAEnum:
    return SAEnum(cls, native_enum=False, create_constraint=True, length=32,
                  name=cls.__name__.lower(), values_callable=lambda e: [m.value for m in e])


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
