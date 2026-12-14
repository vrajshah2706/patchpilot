"""fix reviews pull request column name

Revision ID: f765c7e982bf
Revises: 5f4fca5ce17e
Create Date: 2026-12-14 20:51:15.458525

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f765c7e982bf'
down_revision: Union[str, Sequence[str], None] = '5f4fca5ce17e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    columns = {
        column["name"]
        for column in inspector.get_columns("reviews")
    }

    if "pull_requests_id" in columns and "pull_request_id" not in columns:
        op.alter_column(
            "reviews",
            "pull_requests_id",
            new_column_name="pull_request_id",
            existing_type=sa.Uuid(),
            existing_nullable=False,
        )

def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    columns = {
        column["name"]
        for column in inspector.get_columns("reviews")
    }

    if "pull_request_id" in columns and "pull_requests_id" not in columns:
        op.alter_column(
            "reviews",
            "pull_request_id",
            new_column_name="pull_requests_id",
            existing_type=sa.Uuid(),
            existing_nullable=False,
        )
