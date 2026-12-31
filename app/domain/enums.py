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
    HOUSING = "Moradia"
    UTILITIES = "Energia e água"
    INTERNET_PHONE = "Internet e telefone"
    GROCERIES = "Mercado"
    FOOD = "Alimentação"
    CATS = "Gatas"
    DELIVERY = "Delivery"
    TRANSPORT = "Transporte"
    HEALTH = "Saúde"
    LEISURE = "Lazer"
    GAMES = "Jogos"
    EDUCATION = "Educação"
    SUBSCRIPTIONS = "Assinaturas"
    PERSONAL = "Compras pessoais"
    HOME_DECOR = "Casa e decoração"
    GIFTS = "Presentes"
    OTHER = "Outros"
    HOUSE_INVESTMENT = "Investimento para Casa"
    EMERGENCY_FUND = "Reserva de emergência"
    TRAVEL = "Viagem"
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
