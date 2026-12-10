"""
User account database model
- Stores GitHub user profiles 
- Manages ownership relationships to connected repositories 
"""
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.repository import Repository

class User(Base, UUIDPrimaryKeyMixin, CreatedAtMixin): 
    __tablename__ = "users"  

    # Github's numeric ID is stable identity, usernames can change
    github_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    username: Mapped[str] 
    email: Mapped[str | None]

    # Relationships 
    # - A user can have many repositories
    repositories: Mapped[list["Repository"]] = relationship(
        back_populates="user", # to keep in sync 
        # Database deletes the children itself
        cascade="all, delete-orphan",
        passive_deletes=True, # avoid loading child rows
    )