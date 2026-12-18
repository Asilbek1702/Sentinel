"""add repository user ownership

Revision ID: 5f13a7711a2c
Revises: 0ba18ce7f8e1
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "5f13a7711a2c"
down_revision: Union[str, Sequence[str], None] = "0ba18ce7f8e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "repositories",
        sa.Column("user_id", sa.Integer(), nullable=True),
    )

    op.execute(
        "UPDATE repositories SET user_id = 1 WHERE user_id IS NULL"
    )

    op.alter_column(
        "repositories",
        "user_id",
        existing_type=sa.Integer(),
        nullable=False,
    )

    op.create_foreign_key(
        "fk_repositories_user_id_users",
        "repositories",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.create_index(
        "ix_repositories_user_id",
        "repositories",
        ["user_id"],
        unique=False,
    )

    op.drop_index(
        "ix_repositories_full_name",
        table_name="repositories",
    )

    op.create_unique_constraint(
        "uq_repositories_user_full_name",
        "repositories",
        ["user_id", "full_name"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_repositories_user_full_name",
        "repositories",
        type_="unique",
    )

    op.create_index(
        "ix_repositories_full_name",
        "repositories",
        ["full_name"],
        unique=True,
    )

    op.drop_index(
        "ix_repositories_user_id",
        table_name="repositories",
    )

    op.drop_constraint(
        "fk_repositories_user_id_users",
        "repositories",
        type_="foreignkey",
    )

    op.drop_column("repositories", "user_id")
