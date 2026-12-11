"""
Finding Database Model
"""
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPrimaryKeyMixin
from app.models.enums import FindingCategory, FindingSeverity, FindingSource, str_enum

if TYPE_CHECKING:
    from app.models.review import Review

class Finding(UUIDPrimaryKeyMixin, Base): 
    __tablename__ = "findings"

    # Foreign Key 
    review_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reviews.id", ondelete="CASCADE")
    )

    category: Mapped[FindingCategory] = mapped_column(
        str_enum(FindingCategory, "finding_category")
    )
    severity: Mapped[FindingSeverity] = mapped_column(
        str_enum(FindingSeverity, "finding_severity")
    )
    confidence: Mapped[float] 
    file_path:  Mapped[str]
    line_number: Mapped[int]
    title: Mapped[str]
    explanation: Mapped[str] = mapped_column(Text)
    suggested_fix: Mapped[str | None] = mapped_column(Text)

    # Needed for the static vs LLM vs hybrid benchmark.
    source: Mapped[FindingSource] = mapped_column(
        str_enum(FindingSource, "finding_source")
    )
    evidence: Mapped[str] = mapped_column(Text)

    __table_args__ = (
        # Check constraint - Confidence must be between 0-1 
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="confidence_range"),   
        # Serves "findings for this review" AND "...sorted/filtered by severity".
        Index("ix_findings_review_id_severity", "review_id", "severity"),
    )

    # Relationship 
    # - A Finding belongs to a Review
    review: Mapped["Review"] = relationship(back_populates="findings")






