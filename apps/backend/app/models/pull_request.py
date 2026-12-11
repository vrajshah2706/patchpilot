"""
Pull Request Database Model
"""

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.repository import Repository
    from app.models.review import Review


class PullRequest(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "pull_requests"

    # Foreign Key
    repository_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE")
    )
    number: Mapped[int]
    title: Mapped[str]
    head_sha: Mapped[str]
    base_sha: Mapped[str]
    state: Mapped[str]  # GitHub's values: "open" / "closed"

    # Unique Constraint - Combination of repository_id and number cannot repeat
    # also creates index
    __table_args__ = (
        UniqueConstraint(
            "repository_id",
            "number",
            name="uq_pull_requests_repository_id_number",
        ),
    )

    # Relationship
    # - A Pull Request belongs to a Repository
    # - A Pull Request might receive many reviews
    Repository: Mapped["Repository"] = relationship(back_populates="pull_requests")
    reviews: Mapped[list["Review"]] = relationship(
        back_populates="pull_request",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
