"""Response schema for user"""

import uuid

from app.schemas.common import ORMModel


class UserRead(ORMModel):
    id: uuid.UUID
    username: str
