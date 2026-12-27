"""
User installation Database Model
- which github app installations a user is allowed
to use (a link table).
"""

import uuid

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import BigInteger
from app.models.base import Base, CreatedAtMixin


class UserInstallation(CreatedAtMixin, Base):
    __tablename__ = "user_installations"

    # Composite primary key: user_id & installation_id
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    installation_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False
    )
    account_login: Mapped[str]
