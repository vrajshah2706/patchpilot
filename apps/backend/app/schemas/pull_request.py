"""
Response schema for pull request
"""

import uuid
from typing import Literal

from app.schemas.common import ORMModel


class PullRequestRead(ORMModel):
    id: uuid.UUID
    number: int
    title: str
    head_sha: str
    state: Literal["open", "closed"]
