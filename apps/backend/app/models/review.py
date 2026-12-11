"""
Review Database Model
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import ReviewStatus, str_enum

if TYPE_CHECKING:
    from app.models.analysis_job import AnalysisJob
    from app.models.finding import Finding
    from app.models.pull_request import PullRequest


class Review(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "reviews"

    pull_requests_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pull_requests.id", ondelete="CASCADE")
    )
    commit_sha: Mapped[str]
    status: Mapped[ReviewStatus] = mapped_column(
        str_enum(ReviewStatus, "review_status"), default=ReviewStatus.QUEUED
    )
    risk_score: Mapped[float | None]
    started_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]

    # For the cost metric in the benchmark
    prompt_tokens: Mapped[int | None]
    completion_tokens: Mapped[int | None]
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))

    # Unique Constraint - Combination of pull_requests_id and commit_sha cannot repeat
    __table_args__ = (
        UniqueConstraint(
            "pull_requests_id",
            "commit_sha",
            name="uq_reviews_pull_request_id_commit_sha",
        ),
    )

    # Relationship
    # - A Pull Request might receive a review
    # - A Review can contain many findings
    # - A Review can run many analysis jobs
    pull_request: Mapped["PullRequest"] = relationship(back_populates="reviews")
    findings: Mapped[list["Finding"]] = relationship(
        back_populates="review", cascade="all, delete-orphan", passive_deletes=True
    )
    analysis_jobs: Mapped[list["AnalysisJob"]] = relationship(
        back_populates="review", cascade="all, delete-orphan", passive_deletes=True
    )
