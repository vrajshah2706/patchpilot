"""
Response schema for repository
"""

import uuid
from datetime import datetime

from app.schemas.common import ORMModel


class RepositoryRead(ORMModel):
    id: uuid.UUID
    github_repo_id: int
    full_name: str
    created_at: datetime
