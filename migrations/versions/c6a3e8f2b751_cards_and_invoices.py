"""cards managed on the site, and paid invoices

Revision ID: c6a3e8f2b751
Revises: b2f7c1d9e034
Create Date: 2027-01-01 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c6a3e8f2b751"
down_revision: str | Sequence[str] | None = "b2f7c1d9e034"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Copied from the application on purpose: a migration must not change with it.
COLORS = {"Itaú": "orange", "Mercado Pago": "yellow", "Nubank": "purple"}
OTHER_METHODS = ("Pix", "Débito", "Dinheiro", "Boleto", "Alelo", "Transferência", "Outro")


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("cards", sa.Column("name", sa.String(length=80)))
    op.add_column("cards", sa.Column("bank", sa.String(length=80)))
    op.add_column("cards", sa.Column("color", sa.String(length=20)))
    op.add_column("cards", sa.Column("inactive_since", sa.Date()))
    op.add_column("cards", sa.Column("request_id", sa.Uuid()))
    op.create_unique_constraint("uq_cards_request_id", "cards", ["request_id"])
    op.alter_column("cards", "closing_day", nullable=True)
    op.alter_column("cards", "due_day", nullable=True)
    op.add_column("settlements", sa.Column("settled_on", sa.Date()))
    op.add_column("reimbursements", sa.Column("settled_on", sa.Date()))
    op.create_table(
        "invoice_payments",
        sa.Column("payment_method", sa.String(length=30), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("paid_on", sa.Date()),
        sa.ForeignKeyConstraint(["payment_method"], ["cards.payment_method"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("payment_method", "month"),
    )

    for card, color in COLORS.items():
        op.get_bind().execute(
            sa.text(
                "INSERT INTO cards (payment_method) "
                "SELECT DISTINCT payment_method FROM entries WHERE payment_method = :card "
                "AND kind IN ('single', 'installment', 'fixed') "
                "ON CONFLICT (payment_method) DO NOTHING"
            ),
            {"card": card},
        )
        op.get_bind().execute(
            sa.text(
                "UPDATE cards SET name = payment_method, bank = payment_method, color = :color "
                "WHERE payment_method = :card"
            ),
            {"card": card, "color": color},
        )
    for column in ("name", "bank", "color"):
        op.alter_column("cards", column, nullable=False)

    # Paid on the due day, or on an unknown day (null) when the card has none.
    op.execute(
        """
        INSERT INTO invoice_payments (payment_method, month, paid_on)
        SELECT DISTINCT cards.payment_method, settlements.month,
            CASE WHEN cards.due_day IS NOT NULL THEN LEAST(
                settlements.month + cards.due_day - 1,
                (settlements.month + interval '1 month' - interval '1 day')::date
            ) END
        FROM settlements
        JOIN entries ON entries.id = settlements.entry_id
        JOIN cards ON cards.payment_method = entries.payment_method
        WHERE entries.kind IN ('single', 'installment', 'fixed')
        AND settlements.month < date_trunc('month', now() AT TIME ZONE 'America/Sao_Paulo')
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("invoice_payments")
    op.drop_column("reimbursements", "settled_on")
    op.drop_column("settlements", "settled_on")
    # The version before this one cannot read other methods, nor cards without dates.
    known = sa.bindparam("known", expanding=True)
    op.get_bind().execute(
        sa.text(
            "UPDATE entries SET payment_method = 'Outro' WHERE payment_method NOT IN :known"
        ).bindparams(known),
        {"known": [*COLORS, *OTHER_METHODS]},
    )
    op.get_bind().execute(
        sa.text(
            "DELETE FROM cards WHERE payment_method NOT IN :known "
            "OR closing_day IS NULL OR due_day IS NULL"
        ).bindparams(known),
        {"known": list(COLORS)},
    )
    op.alter_column("cards", "due_day", nullable=False)
    op.alter_column("cards", "closing_day", nullable=False)
    op.drop_constraint("uq_cards_request_id", "cards")
    for column in ("request_id", "inactive_since", "color", "bank", "name"):
        op.drop_column("cards", column)
