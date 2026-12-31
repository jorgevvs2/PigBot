"""finance sections: refunds, free goals and investments

Revision ID: c3e8a51f7d24
Revises: 4b1d2c7e9a30
Create Date: 2026-12-30 22:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c3e8a51f7d24"
down_revision: str | Sequence[str] | None = "4b1d2c7e9a30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "reimbursements",
        sa.Column("entry_id", sa.Uuid(), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["entry_id"], ["entries.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("entry_id", "month"),
    )
    op.create_table(
        "investment_config",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("initial_balance", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_investment_config_single_row"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.add_column(
        "goals",
        sa.Column("initial", sa.Numeric(precision=12, scale=2), server_default="0", nullable=False),
    )
    # Until now, the only confirmation of someone else's purchase meant that it was refunded.
    # It stays as paid as well.
    op.execute(
        "INSERT INTO reimbursements (entry_id, month) "
        "SELECT s.entry_id, s.month FROM settlements s "
        "JOIN entries e ON e.id = s.entry_id WHERE e.person IS NOT NULL"
    )
    # These goals were always on screen, even before being saved.
    op.execute(
        "INSERT INTO goals (category, name) VALUES "
        "('Meta: Casa', 'Casa'), ('Meta: Reserva', 'Reserva'), ('Meta: Viagem', 'Viagem') "
        "ON CONFLICT DO NOTHING"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("goals", "initial")
    op.drop_table("investment_config")
    op.drop_table("reimbursements")
