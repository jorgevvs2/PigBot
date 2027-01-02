"""where savings come from, and how much to save per month

Revision ID: d9b4f6a1c872
Revises: c6a3e8f2b751
Create Date: 2027-01-01 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d9b4f6a1c872"
down_revision: str | Sequence[str] | None = "c6a3e8f2b751"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("entries", sa.Column("saved_from", sa.String(length=80)))
    op.add_column("goals", sa.Column("monthly", sa.Numeric(precision=12, scale=2)))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("goals", "monthly")
    op.drop_column("entries", "saved_from")
