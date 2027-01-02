"""categories of the redesign

Revision ID: b2f7c1d9e034
Revises: a8d4e6c1b527
Create Date: 2027-01-01 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b2f7c1d9e034"
down_revision: str | Sequence[str] | None = "a8d4e6c1b527"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Copied from the application on purpose: a migration must not change with it.
NEW_NAMES = {
    "Moradia": "Casa",
    "Energia e água": "Casa",
    "Internet e telefone": "Casa",
    "Casa e decoração": "Casa",
    "Investimento para Casa": "Casa",
    "Alimentação": "Lazer",
    "Delivery": "Lazer",
    "Jogos": "Lazer",
    "Assinaturas": "Lazer",
    "Viagem": "Lazer",
    "Gatas": "Pets",
    "Compras pessoais": "Outras",
    "Presentes": "Outras",
    "Reserva de emergência": "Outras",
    "Outros": "Outras",
}
# The voucher only buys food, so any old expense category paid with it is groceries.
VOUCHER_NAMES = [*NEW_NAMES, "Mercado", "Transporte", "Lazer", "Saúde", "Educação"]


def upgrade() -> None:
    """Upgrade schema."""
    names = sa.bindparam("names", expanding=True)
    op.get_bind().execute(
        sa.text(
            "UPDATE entries SET category = 'Mercado' "
            "WHERE kind IN ('single', 'installment', 'fixed') "
            "AND payment_method = 'Alelo' AND category IN :names"
        ).bindparams(names),
        {"names": VOUCHER_NAMES},
    )
    op.get_bind().execute(
        sa.text(
            "UPDATE expense_drafts SET data = jsonb_set(data, '{category}', '\"Mercado\"') "
            "WHERE data->>'payment_method' = 'Alelo' AND data->>'category' IN :names"
        ).bindparams(names),
        {"names": VOUCHER_NAMES},
    )
    for old, new in NEW_NAMES.items():
        values = {"old": old, "new": new}
        op.get_bind().execute(
            sa.text("UPDATE entries SET category = :new WHERE category = :old"), values
        )
        op.get_bind().execute(
            sa.text(
                "UPDATE expense_drafts "
                "SET data = jsonb_set(data, '{category}', to_jsonb(CAST(:new AS text))) "
                "WHERE data->>'category' = :old"
            ),
            values,
        )
        # Limits of categories that are now one add up.
        op.get_bind().execute(
            sa.text(
                "WITH moved AS "
                "(DELETE FROM category_limits WHERE category = :old RETURNING amount) "
                "INSERT INTO category_limits (category, amount) "
                "SELECT :new, amount FROM moved "
                "ON CONFLICT (category) "
                "DO UPDATE SET amount = category_limits.amount + excluded.amount"
            ),
            values,
        )


def downgrade() -> None:
    """Downgrade schema."""
    raise NotImplementedError(
        "Várias categorias viraram uma só. Para voltar, restaure o backup feito antes da migração."
    )
