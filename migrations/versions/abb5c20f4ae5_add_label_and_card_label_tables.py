"""add label and card_label tables

Revision ID: abb5c20f4ae5
Revises: 1fbb08c15d79
Create Date: 2026-12-16 02:34:30.639550

"""

import sqlalchemy as sa
from alembic import op

# Revision identifiers, used by Alembic.
revision = "abb5c20f4ae5"
down_revision = "1fbb08c15d79"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "labels",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("board_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.Column("color", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("board_id", "name", name="uq_labels_board_name"),
    )
    with op.batch_alter_table("labels", schema=None) as batch_op:
        batch_op.create_index(
            "ix_labels_board_name", ["board_id", "name"], unique=False
        )

    op.create_table(
        "card_labels",
        sa.Column("card_id", sa.Integer(), nullable=False),
        sa.Column("label_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["card_id"], ["cards.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["label_id"], ["labels.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("card_id", "label_id"),
    )
    with op.batch_alter_table("card_labels", schema=None) as batch_op:
        batch_op.create_index("ix_card_labels_card_id", ["card_id"], unique=False)
        batch_op.create_index("ix_card_labels_label_id", ["label_id"], unique=False)


def downgrade():
    with op.batch_alter_table("card_labels", schema=None) as batch_op:
        batch_op.drop_index("ix_card_labels_label_id")
        batch_op.drop_index("ix_card_labels_card_id")

    op.drop_table("card_labels")
    with op.batch_alter_table("labels", schema=None) as batch_op:
        batch_op.drop_index("ix_labels_board_name")

    op.drop_table("labels")
