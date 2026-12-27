"""
Response schema for repository
"""

import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class RepositoryRead(ORMModel):
    id: uuid.UUID
    github_repo_id: int
    full_name: str
    created_at: datetime


class RepositoryCreate(BaseModel):
    installation_id: int
    github_repo_id: int
