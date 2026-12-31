"""id of the Pix transaction

Revision ID: f3c9b7d2a815
Revises: e7a2c4d8f160
Create Date: 2026-12-31 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f3c9b7d2a815"
down_revision: str | Sequence[str] | None = "e7a2c4d8f160"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("expense_drafts", sa.Column("pix_id", sa.String(32), nullable=True))
    op.add_column("entries", sa.Column("pix_id", sa.String(32), nullable=True))
    op.create_unique_constraint("uq_entries_pix_id", "entries", ["pix_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("uq_entries_pix_id", "entries", type_="unique")
    op.drop_column("entries", "pix_id")
    op.drop_column("expense_drafts", "pix_id")
