"""
Analysis Job Database Model
"""
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import JobStatus, str_enum

if TYPE_CHECKING:
    from app.models.review import Review

class AnalysisJob(UUIDPrimaryKeyMixin, CreatedAtMixin, Base): 
    __tablename__ = "analysis_jobs"

    # Foreign Key 
    review_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reviews.id", ondelete="CASCADE"), index=True
    )
    
    # Derived from the event (e.g. "repo_id:pr_number:commit_sha")
    # so a duplicate webhook produces the same key and hits the unique constraint.
    idempotency_key: Mapped[str] = mapped_column(unique=True)
    status: Mapped[JobStatus] = mapped_column(
        str_enum(JobStatus, "job_status"), default=JobStatus.QUEUED
    )
    attempts: Mapped[int] = mapped_column(default=0, server_default="0") 
    error_message: Mapped[str | None] = mapped_column(Text) 
    completed_at: Mapped[datetime | None]

    # Relationship
    # - A Analysis Job belongs to a Review
    review: Mapped["Review"] = relationship(back_populates="analysis_jobs")





