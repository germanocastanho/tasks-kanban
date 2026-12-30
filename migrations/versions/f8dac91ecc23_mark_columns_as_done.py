"""mark columns as done

Revision ID: f8dac91ecc23
Revises: 9246f1836ed9
Create Date: 2026-12-30 13:12:47.379915

"""

import sqlalchemy as sa
from alembic import op

# Revision identifiers, used by Alembic.
revision = "f8dac91ecc23"
down_revision = "9246f1836ed9"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("columns", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "is_done", sa.Boolean(), server_default=sa.false(), nullable=False
            )
        )
        batch_op.drop_column("wip_limit")

    op.execute("UPDATE columns SET is_done = true WHERE name = 'Done'")


def downgrade():
    with op.batch_alter_table("columns", schema=None) as batch_op:
        batch_op.add_column(sa.Column("wip_limit", sa.Integer(), nullable=True))
        batch_op.drop_column("is_done")
