"""Add suggestion guard reason

Revision ID: c193d84aa6c1
Revises: e7817feb0381
Create Date: 2026-12-03

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c193d84aa6c1"
down_revision: Union[str, Sequence[str], None] = "e7817feb0381"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("suggestions", sa.Column("guard_reason", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("suggestions", "guard_reason")
