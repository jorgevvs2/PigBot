"""The invented year shown in the public demo. Nothing here comes from real people."""

from datetime import date
from typing import Any

from app.domain.months import add_months

# The site shows this same day as today: see DEMO_TODAY in frontend/src/demo.ts.
TODAY = date(2026, 10, 15)
PERSON_NAME = "Marina"

type Row = dict[str, Any]


def _row(kind: str, description: str, category: str, amount: str, day: int, **extra: Any) -> Row:
    return {
        "kind": kind,
        "description": description,
        "category": category,
        "amount": amount,
        "day": day,
        "start_month": "2026-01",
        **extra,
    }


def _fixed(description: str, category: str, method: str, amount: str, day: int) -> Row:
    return _row("fixed", description, category, amount, day, payment_method=method)


def _installment(
    description: str,
    category: str,
    method: str,
    amount: str,
    day: int,
    start: str,
    total: int,
    bought: str,
) -> Row:
    return _row(
        "installment",
        description,
        category,
        amount,
        day,
        payment_method=method,
        start_month=start,
        total_months=total,
        occurred_on=bought,
    )


def _monthly(
    description: str,
    category: str,
    method: str | None,
    day: int,
    amounts: str,
    kind: str = "single",
    bought: int | None = None,
) -> list[Row]:
    """One entry for each month, from January. A dash skips the month.

    Of a card purchase, day is when the invoice is due, and bought is a day of the month before.
    """
    return [
        _row(
            kind,
            description,
            category,
            amount,
            day,
            payment_method=method,
            start_month=f"2026-{n:02}",
            occurred_on=bought and str(add_months(date(2026, n, 1), -1).replace(day=bought)),
        )
        for n, amount in enumerate(amounts.split(), start=1)
        if amount != "-"
    ]


ENTRIES: list[Row] = [
    _row("fixed_income", "Salário", "Salário", "6800.00", 5),
    *_monthly(
        "Projeto freelance", "Outros", None, 12, "- 650 - 900 - 480 1200 - 750 850 - -", "income"
    ),
    _row("income", "13º salário", "Salário", "6100.00", 18, start_month="2026-12"),
    _fixed("Aluguel", "Moradia", "Boleto", "1850.00", 10),
    _fixed("Internet e celular", "Internet e telefone", "Débito", "149.90", 12),
    _fixed("Academia", "Saúde", "Nubank", "119.90", 8),
    _fixed("Streaming de filmes", "Assinaturas", "Nubank", "44.90", 8),
    _fixed("Música", "Assinaturas", "Nubank", "23.90", 8),
    _fixed("Curso de inglês", "Educação", "Pix", "280.00", 6),
    {
        **_installment(
            "Geladeira",
            "Casa e decoração",
            "Itaú",
            "289.90",
            11,
            "2026-01",
            12,
            bought="2025-09-20",
        ),
        "paid_before": 3,
    },
    _installment(
        "Notebook", "Compras pessoais", "Nubank", "349.90", 8, "2026-03", 12, bought="2026-02-14"
    ),
    _installment(
        "Sofá", "Casa e decoração", "Mercado Pago", "215.00", 14, "2026-08", 6, bought="2026-07-18"
    ),
    {
        **_installment(
            "Celular do Bruno", "Outros", "Nubank", "189.00", 8, "2026-06", 10, bought="2026-05-09"
        ),
        "person": "Bruno",
    },
    {
        **_row(
            "single",
            "Presente em grupo",
            "Presentes",
            "140.00",
            11,
            payment_method="Itaú",
            occurred_on="2026-09-26",
        ),
        "start_month": "2026-10",
        "person": "Carla",
    },
    *_monthly(
        "Conta de luz",
        "Energia e água",
        "Boleto",
        15,
        "182.40 176.10 168.75 151.20 139.80 132.45 128.90 134.60 147.30 158.20 165 178",
    ),
    *_monthly(
        "Compra do mês",
        "Mercado",
        "Alelo",
        7,
        "512.30 486.75 530.10 498.40 521.90 507.65 489.20 533.80 515.45 526.70 520 580",
    ),
    *_monthly(
        "Feira",
        "Mercado",
        "Pix",
        13,
        "96.50 88 102.40 91.30 85.70 99.90 94.20 87.60 105.10 92.80 - -",
    ),
    *_monthly(
        "Almoços",
        "Alimentação",
        "Alelo",
        14,
        "168 154.50 176.20 149.90 181.40 163.30 158.70 172.60 166.10 142.80 - -",
    ),
    *_monthly(
        "Pizza de sexta",
        "Delivery",
        "Nubank",
        8,
        "72.90 - 68.50 81.90 - 74.90 89.80 65.90 - 78.90 - -",
        bought=23,
    ),
    *_monthly(
        "Combustível",
        "Transporte",
        "Débito",
        9,
        "210 185 225.50 198 204.30 231 189.90 215 207.40 220 - -",
    ),
    *_monthly(
        "Ração e areia",
        "Gatas",
        "Pix",
        11,
        "164.90 164.90 172.50 172.50 169 178.90 178.90 181 181 184.50 185 185",
    ),
    *_monthly("Cinema", "Lazer", "Nubank", 8, "64 - 58 - 72 - 60 - 66 62 - -", bought=17),
    *_monthly("Farmácia", "Saúde", "Pix", 4, "- 48.70 - 86.20 32.90 - 54.30 - 41.80 63.40 - -"),
    *_monthly("Vacina das gatas", "Gatas", "Pix", 21, "- - - 240 - - - - - 260 - -"),
    *_monthly("Jogo novo", "Jogos", "Nubank", 8, "- 129.90 - - - 89.90 - - - - 149.90 -", bought=9),
    *_monthly("Show", "Lazer", "Itaú", 11, "- - - - 180 - - - - 210 - -", bought=19),
    *_monthly("Presentes de Natal", "Presentes", "Pix", 11, "- - - - - - - - - - - 650"),
    *_monthly("Passagens", "Viagem", "Itaú", 11, "- - - - - - 780 - - - - -", bought=18),
    _row("opening_balance", "Reserva que já existia", "Meta: Reserva", "4500.00", 1),
    _row("opening_balance", "Poupança antiga", "Guardado sem meta", "800.00", 1),
    *_monthly(
        "Aporte: Reserva",
        "Meta: Reserva",
        None,
        6,
        "400 400 400 400 400 400 300 400 400 400 400 400",
        "contribution",
    ),
    *_monthly(
        "Aporte: Viagem",
        "Meta: Viagem",
        None,
        6,
        "250 250 250 250 250 250 - 250 250 250 250 250",
        "contribution",
    ),
    *_monthly(
        "Aporte: Casa",
        "Meta: Casa",
        None,
        20,
        "300 300 300 300 300 300 300 300 300 300 300 900",
        "contribution",
    ),
    *_monthly(
        "Tesouro Direto",
        "Investimentos",
        None,
        7,
        "300 300 300 300 300 300 300 300 300 300 300 300",
        "investment",
    ),
    *_monthly(
        "Rendimento",
        "Investimentos",
        None,
        1,
        "52.10 54.80 57.95 60.70 64.15 67.30 70.85 68.20 71.40 75.10 - -",
        "yield",
    ),
    *_monthly(
        "Resgate para a viagem",
        "Investimentos",
        None,
        10,
        "- - - - - - 700 - - - - -",
        "redemption",
    ),
]

GOALS = {"Casa": "40000.00", "Reserva": "8000.00", "Viagem": "3500.00"}
CARDS = {"Nubank": (1, 8), "Itaú": (4, 11), "Mercado Pago": (7, 14)}
LIMITS = {
    "Mercado": "700.00",
    "Alimentação": "200.00",
    "Lazer": "250.00",
    "Transporte": "250.00",
    "Gatas": "300.00",
    "Delivery": "120.00",
}
INITIAL_INVESTMENT = "6200.00"
VOUCHER = {
    "start_month": "2026-01",
    "opening_balance": "120.00",
    "monthly_credit": "700.00",
    "credit_day": 1,
}
