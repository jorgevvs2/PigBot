"""several expenses in the same message

Revision ID: e7a2c4d8f160
Revises: d5f1b0a94e63
Create Date: 2026-12-31 11:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e7a2c4d8f160"
down_revision: str | Sequence[str] | None = "d5f1b0a94e63"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("expense_drafts", sa.Column("batch_id", sa.Uuid(), nullable=True))
    op.add_column(
        "expense_drafts", sa.Column("position", sa.Integer(), server_default="0", nullable=False)
    )
    op.create_index("ix_expense_drafts_batch_id", "expense_drafts", ["batch_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_expense_drafts_batch_id", table_name="expense_drafts")
    op.drop_column("expense_drafts", "position")
    op.drop_column("expense_drafts", "batch_id")
