"""Add structured image metadata facets

Revision ID: 7b4e9d2c1a8f
Revises: c193d84aa6c1
Create Date: 2026-12-13

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7b4e9d2c1a8f"
down_revision: Union[str, Sequence[str], None] = "c193d84aa6c1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("images", sa.Column("activity", sa.String(length=255), nullable=True))
    op.add_column("images", sa.Column("environment", sa.String(length=255), nullable=True))
    op.add_column("images", sa.Column("interactions", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("images", "interactions")
    op.drop_column("images", "environment")
    op.drop_column("images", "activity")
