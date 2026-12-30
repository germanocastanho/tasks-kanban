"""add preferences table

Revision ID: 9246f1836ed9
Revises: 6ca3f2d1
Create Date: 2026-12-30 11:29:48.707545

"""

import sqlalchemy as sa
from alembic import op

# Revision identifiers, used by Alembic.
revision = "9246f1836ed9"
down_revision = "6ca3f2d1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "preferences",
        sa.Column("name", sa.String(length=20), nullable=False),
        sa.Column("value", sa.String(length=20), nullable=False),
        sa.PrimaryKeyConstraint("name"),
    )


def downgrade():
    op.drop_table("preferences")
