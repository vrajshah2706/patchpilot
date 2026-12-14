"""
Response schema for Finding
"""

import uuid

from app.models.enums import FindingCategory, FindingSeverity, FindingSource
from app.schemas.common import ORMModel


class FindingRead(ORMModel):
    id: uuid.UUID
    category: FindingCategory
    severity: FindingSeverity
    confidence: float
    file_path: str
    line_number: int
    title: str
    explanation: str
    suggested_fix: str | None
    source: FindingSource
    evidence: str
