
"""rename pull_requests_id to pull_request_id

Revision ID: 5f4fca5ce17e
Revises: 9c7672e653c3
"""

from typing import Sequence, Union

from alembic import op


revision: str = "5f4fca5ce17e"
down_revision: Union[str, Sequence[str], None] = "9c7672e653c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """No-op: the column is created with its final name."""


def downgrade() -> None:
    """No-op: the table is removed by the previous migration."""
