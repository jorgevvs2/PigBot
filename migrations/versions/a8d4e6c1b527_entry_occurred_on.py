"""day an entry happened, when it is not the due date

Revision ID: a8d4e6c1b527
Revises: f3c9b7d2a815
Create Date: 2027-01-01 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a8d4e6c1b527"
down_revision: str | Sequence[str] | None = "f3c9b7d2a815"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("entries", sa.Column("occurred_on", sa.Date(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("entries", "occurred_on")
