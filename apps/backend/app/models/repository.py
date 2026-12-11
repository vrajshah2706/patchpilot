"""
GitHub repository database model 
- Defines the Repository entity
- linking tracked GitHub repositories and
  GitHub App installations to their owning User account.
"""
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.pull_request import PullRequest
    from app.models.user import User

class Repository(Base, UUIDPrimaryKeyMixin, CreatedAtMixin): 
    __tablename__ = "repositories"

    # Foreign key
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    github_repo_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    full_name: Mapped[str]
    # FIXME: Filled in once the Github app is installed
    installation_id: Mapped[int | None] = mapped_column(BigInteger)

    # Relationships
    # - A Repository belongs to a User
    # - A Repository can have many Pull Requests
    user: Mapped["User"] = relationship(
        back_populates="repositories" , # to keep in sync 
    )
    pull_requests: Mapped[list["PullRequest"]] = relationship(
        back_populates="repository",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
