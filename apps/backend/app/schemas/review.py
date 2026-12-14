"""
Response schema for Review
"""
import uuid
from datetime import datetime

from app.models.enums import ReviewStatus
from app.schemas.common import ORMModel


class ReviewRead(ORMModel):
    id: uuid.UUID
    pull_request_id: uuid.UUID
    commit_sha: str
    status: ReviewStatus
    risk_score: float | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime 

