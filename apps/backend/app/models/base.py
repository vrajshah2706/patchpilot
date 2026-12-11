"""
Declarative base class and reusable ORM mixins.
- global SQLAlchemy metadata naming conventions for Alembic,
- enforces timezone-aware datetime mapping, and provides common mixins
  for UUID primary keys and creation timestamps
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, MetaData, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Consistent constraint names let Alembic reliably drop/alter them later
convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base class for all models."""

    # defining naming convention for constraints and indexes to ensure consistent naming across the database
    metadata = MetaData(naming_convention=convention)

    # Every 'Mapped[datetime]' becomes timestamptz (timezone-aware) automatically.
    type_annotation_map = {datetime: DateTime(timezone=True)}


# Mixin - Class provides coloumns
class UUIDPrimaryKeyMixin:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
