"""entry backup fields

Revision ID: 4b1d2c7e9a30
Revises: 90c7ef0de29d
Create Date: 2026-12-30 20:45:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4b1d2c7e9a30"
down_revision: str | Sequence[str] | None = "90c7ef0de29d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("entries", sa.Column("external_id", sa.String(length=100), nullable=True))
    op.add_column("entries", sa.Column("source", sa.String(length=200), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("entries", "source")
    op.drop_column("entries", "external_id")
