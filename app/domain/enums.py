from collections import Counter
from collections.abc import Container
from enum import StrEnum


class EntryKind(StrEnum):
    SINGLE = "single"
    INSTALLMENT = "installment"
    FIXED = "fixed"
    INCOME = "income"
    FIXED_INCOME = "fixed_income"
    CONTRIBUTION = "contribution"
    OPENING_BALANCE = "opening_balance"
    INVESTMENT = "investment"
    REDEMPTION = "redemption"
    YIELD = "yield"


EXPENSE_KINDS = frozenset({EntryKind.SINGLE, EntryKind.INSTALLMENT, EntryKind.FIXED})
INCOME_KINDS = frozenset({EntryKind.INCOME, EntryKind.FIXED_INCOME})
SAVING_KINDS = frozenset({EntryKind.CONTRIBUTION, EntryKind.OPENING_BALANCE})
INVESTMENT_KINDS = frozenset({EntryKind.INVESTMENT, EntryKind.REDEMPTION, EntryKind.YIELD})

KIND_LABELS = {
    EntryKind.SINGLE: "Gasto único",
    EntryKind.INSTALLMENT: "Parcelado",
    EntryKind.FIXED: "Fixo",
    EntryKind.INCOME: "Receita",
    EntryKind.FIXED_INCOME: "Receita fixa",
    EntryKind.CONTRIBUTION: "Aporte",
    EntryKind.OPENING_BALANCE: "Saldo inicial",
    EntryKind.INVESTMENT: "Aplicação",
    EntryKind.REDEMPTION: "Resgate",
    EntryKind.YIELD: "Rendimento",
}


class Category(StrEnum):
    HOME = "Casa"
    GROCERIES = "Mercado"
    TRANSPORT = "Transporte"
    LEISURE = "Lazer"
    PETS = "Pets"
    HEALTH = "Saúde"
    EDUCATION = "Educação"
    OTHER = "Outras"
    SALARY = "Salário"
    GOAL_HOUSE = "Meta: Casa"
    GOAL_RESERVE = "Meta: Reserva"
    GOAL_TRAVEL = "Meta: Viagem"
    SAVED_NO_GOAL = "Guardado sem meta"
    INVESTMENTS = "Investimentos"


# Goals created on the site get their own category, always with this prefix.
GOAL_PREFIX = "Meta: "
CATEGORY_LENGTH = 50
INCOME_CATEGORIES = (Category.SALARY, Category.OTHER)
INVESTMENT_CATEGORIES = (Category.INVESTMENTS, Category.OTHER)
EXPENSE_CATEGORIES = tuple(
    c
    for c in Category
    if not c.startswith(GOAL_PREFIX)
    and c not in (Category.SAVED_NO_GOAL, Category.INVESTMENTS, Category.SALARY)
)


# Names used before the categories of the design, which old files and buttons still carry.
RETIRED_CATEGORIES: dict[str, Category] = {
    "Moradia": Category.HOME,
    "Energia e água": Category.HOME,
    "Internet e telefone": Category.HOME,
    "Casa e decoração": Category.HOME,
    "Investimento para Casa": Category.HOME,
    "Alimentação": Category.LEISURE,
    "Delivery": Category.LEISURE,
    "Jogos": Category.LEISURE,
    "Assinaturas": Category.LEISURE,
    "Viagem": Category.LEISURE,
    "Gatas": Category.PETS,
    "Compras pessoais": Category.OTHER,
    "Presentes": Category.OTHER,
    "Reserva de emergência": Category.OTHER,
    "Outros": Category.OTHER,
}
# Old names that did not change. The voucher only buys food, so these move when paid with it.
_KEPT_CATEGORIES = (
    Category.GROCERIES,
    Category.TRANSPORT,
    Category.LEISURE,
    Category.HEALTH,
    Category.EDUCATION,
)

# The ones that join several names of before.
JOINED_CATEGORIES = frozenset(
    category
    for category, names in Counter([*RETIRED_CATEGORIES.values(), *_KEPT_CATEGORIES]).items()
    if names > 1
)


def current_category(name: str, payment_method: str | None = None) -> str:
    """The category of today for a name of before. Give the payment method of expenses only."""
    old = name in RETIRED_CATEGORIES or name in _KEPT_CATEGORIES
    if old and payment_method == PaymentMethod.ALELO:
        return Category.GROCERIES
    return RETIRED_CATEGORIES.get(name, name)


def goal_category(name: str, taken: Container[str]) -> str:
    """A category for a new goal, different from the ones already taken."""
    base = category = f"{GOAL_PREFIX}{name}"[:CATEGORY_LENGTH].strip()
    number = 2
    while category in taken:
        suffix = f" {number}"
        category = base[: CATEGORY_LENGTH - len(suffix)] + suffix
        number += 1
    return category


def is_valid_category(kind: EntryKind, category: str) -> bool:
    """Whether the kind accepts the category. Goals still have to exist in the database."""
    if kind in SAVING_KINDS and category.startswith(GOAL_PREFIX):
        return True
    return category in categories_for(kind)


def categories_for(kind: EntryKind) -> tuple[Category, ...]:
    """Fixed categories of a kind. Savings also accept the goals."""
    if kind in EXPENSE_KINDS:
        return EXPENSE_CATEGORIES
    if kind in INCOME_KINDS:
        return INCOME_CATEGORIES
    if kind in INVESTMENT_KINDS:
        return INVESTMENT_CATEGORIES
    return (Category.SAVED_NO_GOAL,)


class PaymentMethod(StrEnum):
    PIX = "Pix"
    DEBIT = "Débito"
    CASH = "Dinheiro"
    BOLETO = "Boleto"
    ITAU = "Itaú"
    MERCADO_PAGO = "Mercado Pago"
    NUBANK = "Nubank"
    ALELO = "Alelo"
    TRANSFER = "Transferência"
    OTHER = "Outro"
