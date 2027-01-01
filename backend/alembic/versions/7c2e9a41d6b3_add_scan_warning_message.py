"""add scan warning message

Revision ID: 7c2e9a41d6b3
Revises: 1ad18b3efb9d
Create Date: 2027-01-01 22:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7c2e9a41d6b3'
down_revision: Union[str, Sequence[str], None] = '1ad18b3efb9d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "scans",
        sa.Column("warning_message", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("scans", "warning_message")
