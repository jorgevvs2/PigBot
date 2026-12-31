"""card dates and expenses waiting for confirmation

Revision ID: d5f1b0a94e63
Revises: c3e8a51f7d24
Create Date: 2026-12-31 00:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "d5f1b0a94e63"
down_revision: str | Sequence[str] | None = "c3e8a51f7d24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "cards",
        sa.Column("payment_method", sa.String(length=30), nullable=False),
        sa.Column("closing_day", sa.Integer(), nullable=False),
        sa.Column("due_day", sa.Integer(), nullable=False),
        sa.CheckConstraint("closing_day BETWEEN 1 AND 31", name="ck_cards_closing_day"),
        sa.CheckConstraint("due_day BETWEEN 1 AND 31", name="ck_cards_due_day"),
        sa.PrimaryKeyConstraint("payment_method"),
    )
    op.create_table(
        "expense_drafts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("data", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("expense_drafts")
    op.drop_table("cards")
