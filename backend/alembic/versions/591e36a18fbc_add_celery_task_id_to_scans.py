"""add celery task id to scans

Revision ID: 591e36a18fbc
Revises: 4ccce5360f3a
Create Date: 2026-12-09 11:59:29.802809

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '591e36a18fbc'
down_revision: Union[str, Sequence[str], None] = '4ccce5360f3a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "scans",
        sa.Column("celery_task_id", sa.String(length=255), nullable=True),
    )

    op.create_unique_constraint(
        "uq_scans_celery_task_id",
        "scans",
        ["celery_task_id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_scans_celery_task_id",
        "scans",
        type_="unique",
    )

    op.drop_column("scans", "celery_task_id")
