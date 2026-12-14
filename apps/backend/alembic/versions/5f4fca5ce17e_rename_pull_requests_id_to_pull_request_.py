"""rename pull_requests_id to pull_request_id

Revision ID: 5f4fca5ce17e
Revises: 9c7672e653c3
Create Date: 2026-12-14 20:17:19.896551

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5f4fca5ce17e'
down_revision: Union[str, Sequence[str], None] = '9c7672e653c3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "reviews",
        "pull_requests_id",
        new_column_name="pull_request_id",
    )


def downgrade() -> None:
    op.alter_column(
        "reviews",
        "pull_request_id",
        new_column_name="pull_requests_id",
    )