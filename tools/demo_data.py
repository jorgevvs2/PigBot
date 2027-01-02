"""The invented year shown in the public demo. Nothing here comes from real people.

October is the month of the screens of the design, and the site is compared with them.
"""

from datetime import date
from typing import Any

# The site shows this same day as today: see DEMO_TODAY in frontend/src/demo.ts.
TODAY = date(2026, 10, 18)
PERSON_NAME = "Caio"

type Row = dict[str, Any]


def _entry(kind: str, description: str, category: str, amount: str, day: str, **extra: Any) -> Row:
    """For /entries. The day is the one in which it counts."""
    return {
        "kind": kind,
        "description": description,
        "category": category,
        "amount": amount,
        "start_month": day[:7],
        "day": int(day[8:]),
        **extra,
    }


def _expense(
    description: str, category: str, method: str, amount: str, bought: str, **extra: Any
) -> Row:
    """For /expenses, where the API finds out the invoice."""
    return {
        "kind": "single",
        "description": description,
        "category": category,
        "payment_method": method,
        "amount": amount,
        "occurred_on": bought,
        **extra,
    }


def _fixed(
    description: str, category: str, method: str, amount: str, first: str, months: int | None = None
) -> Row:
    return _expense(description, category, method, amount, first, kind="fixed", total_months=months)


def _installments(
    description: str,
    category: str,
    method: str,
    amount: str,
    bought: str,
    total: int,
    paid_before: int = 0,
) -> Row:
    return _expense(
        description,
        category,
        method,
        amount,
        bought,
        kind="installment",
        total_months=total,
        paid_before=paid_before,
    )


def _monthly(description: str, category: str, method: str, day: int, amounts: str) -> list[Row]:
    """One purchase for each month, from January. A dash skips the month."""
    return [
        _expense(description, category, method, amount, f"2026-{number:02}-{day:02}")
        for number, amount in enumerate(amounts.split(), start=1)
        if amount != "-"
    ]


def _small(month: str, category: str, purchases: str) -> list[Row]:
    """Small purchases that complete a month, as "day name amount method", one for each line."""
    rows = []
    for line in purchases.strip().splitlines():
        day, *name, amount, method = line.split()
        bought = f"{month}-{int(day):02}"
        rows.append(_expense(" ".join(name), category, method, amount, bought))
    return rows


def _saving(
    category: str, amount: str, day: str, account: str, saved_from: str | None = None
) -> Row:
    """Without saved_from, it is money from before."""
    return _entry(
        "contribution" if saved_from else "opening_balance",
        "Aporte" if saved_from else "Saldo inicial",
        category,
        amount,
        day,
        payment_method=account,
        saved_from=saved_from,
    )


TRIP, RESERVE, NOTEBOOK = "Meta: Viagem", "Meta: Reserva", "Meta: Notebook novo"

ENTRIES: list[Row] = [
    # What 2026 starts with.
    _entry("income", "Sobra de 2025", "Outras", "150.00", "2025-12-31"),
    # Caio got a raise in October, when Ana started to work.
    _entry("fixed_income", "Salário do Caio", "Salário", "3240.00", "2026-01-05", total_months=9),
    _entry("fixed_income", "Salário do Caio", "Salário", "3800.00", "2026-10-05"),
    _entry("fixed_income", "Salário da Ana", "Salário", "2400.00", "2026-10-20"),
    _entry("income", "Trabalho extra", "Outras", "500.00", "2026-07-12"),
    _entry("income", "Trabalho extra", "Outras", "300.00", "2026-09-12"),
    _entry("income", "Trabalho extra", "Outras", "300.00", "2026-10-12"),
    _saving(TRIP, "1650.00", "2026-01-01", "Mercado Pago"),
    _saving(TRIP, "750.00", "2026-01-01", "Itaú"),
    _saving(NOTEBOOK, "400.00", "2026-01-01", "Mercado Pago"),
    _saving(RESERVE, "500.00", "2026-01-01", "Nubank"),
    _saving("Guardado sem meta", "300.00", "2026-01-01", "Nubank"),
    _saving(TRIP, "200.00", "2026-02-10", "Nubank", "Conta do Itaú"),
    _saving(NOTEBOOK, "250.00", "2026-04-08", "Mercado Pago", "Conta do Nubank"),
    _saving(TRIP, "150.00", "2026-05-10", "Mercado Pago", "Conta do Itaú"),
    _saving(TRIP, "250.00", "2026-08-10", "Itaú", "Conta do Nubank"),
    _saving(RESERVE, "4000.00", "2026-09-01", "Nubank"),
    _saving(NOTEBOOK, "250.00", "2026-09-08", "Mercado Pago", "Conta do Nubank"),
    _saving(TRIP, "200.00", "2026-10-10", "Nubank", "Conta do Itaú"),
    # Already bought, with the first payment after the next month.
    _entry(
        "installment",
        "Colchão",
        "Casa",
        "150.00",
        "2026-12-10",
        payment_method="Boleto",
        total_months=6,
    ),
    _entry(
        "installment",
        "Material escolar",
        "Educação",
        "30.00",
        "2027-01-10",
        payment_method="Boleto",
        total_months=4,
    ),
]

# In the order in which they were registered: of the same day, the site shows the last one first.
EXPENSES: list[Row] = [
    _fixed("Aluguel", "Casa", "Boleto", "850.00", "2026-01-05"),
    _fixed("Energia", "Casa", "Boleto", "170.00", "2026-01-10"),
    _fixed("Água", "Casa", "Boleto", "80.00", "2026-01-25"),
    _fixed("Internet", "Casa", "Mercado Pago", "110.00", "2026-01-03"),
    _fixed("Academia", "Saúde", "Mercado Pago", "90.00", "2026-01-05"),
    _fixed("Streaming", "Lazer", "Itaú", "42.00", "2026-01-10"),
    # It moved to the card in October, in time for the invoice of November.
    _fixed("Cesta de orgânicos", "Mercado", "Pix", "138.00", "2026-01-10", 9),
    _fixed("Cesta de orgânicos", "Mercado", "Nubank", "138.00", "2026-10-10"),
    _installments("Jogo de tabuleiro", "Lazer", "Itaú", "50.00", "2025-10-05", 4, 3),
    _installments("Conserto do carro", "Transporte", "Itaú", "160.00", "2025-09-10", 6, 4),
    _installments("Geladeira", "Casa", "Mercado Pago", "180.00", "2025-06-12", 10, 7),
    _installments("Passagens de férias", "Lazer", "Itaú", "250.00", "2025-10-08", 6, 3),
    _installments("Tratamento dentário", "Saúde", "Itaú", "100.00", "2026-03-10", 4),
    _installments("Pintura da sala", "Casa", "Itaú", "190.00", "2026-03-07", 2),
    _installments("Bateria do carro", "Transporte", "Mercado Pago", "190.00", "2026-04-09", 2),
    _installments("Pneus", "Transporte", "Banco Exemplo", "270.00", "2026-05-06", 3),
    _installments("Violão", "Lazer", "Boleto", "140.00", "2026-06-05", 6),
    _installments("Óculos", "Saúde", "Itaú", "100.00", "2026-06-13", 4),
    _installments("Seguro do carro", "Transporte", "Mercado Pago", "150.00", "2026-07-08", 3),
    _installments("Exames da gata", "Pets", "Itaú", "160.00", "2026-07-14", 2),
    _installments("Compra no atacado", "Mercado", "Boleto", "90.00", "2026-09-05", 2),
    *_monthly("Gasolina", "Transporte", "Nubank", 15, "150 150 150 150 150 150 150 150 150 150"),
    *_monthly("Supermercado", "Mercado", "Itaú", 15, "210 205 225 200 215 220 230 212 120 215"),
    *_monthly("Mercado da semana", "Mercado", "Nubank", 22, "130 110 140 100 120 125 130 112 120"),
    *_monthly("Feira da semana", "Mercado", "Pix", 4, "80 65 95 70 90 95 100 76 50"),
    *_monthly("Feira da semana", "Mercado", "Pix", 18, "80 70 100 70 95 100 100 76 52"),
    *_monthly("Táxi", "Transporte", "Pix", 8, "40 20 50 20 40 50 70 40 40 38"),
    *_monthly("Cinema", "Lazer", "Débito", 19, "60 60 60 - 60 70 70 64"),
    *_monthly("Jantar fora", "Lazer", "Mercado Pago", 26, "60 - 120 - - 130 140 - 180"),
    *_monthly("Ração", "Pets", "Pix", 17, "100 100 110 100 110 110 150 110"),
    *_monthly("Banho e tosa", "Pets", "Nubank", 24, "90 90 90 90 90 90 90 90 90"),
    *_monthly("Farmácia", "Saúde", "Pix", 11, "30 - 80 - 20 80"),
    _expense("Livro", "Lazer", "Pix", "20.00", "2026-04-20"),
    _expense("Boliche", "Lazer", "Débito", "30.00", "2026-05-16"),
    _expense("Show", "Lazer", "Banco Exemplo", "180.00", "2026-07-08"),
    _expense("Conserto do chuveiro", "Casa", "Pix", "180.00", "2026-07-21"),
    _expense("Pizza", "Lazer", "Pix", "30.00", "2026-08-21"),
    *_small(
        "2026-09",
        "Mercado",
        """
        2 Padaria 6 Pix
        7 Padaria 7 Pix
        12 Padaria 7 Pix
        17 Padaria 6 Pix
        23 Padaria 7 Pix
        28 Padaria 7 Pix
        """,
    ),
    *_small(
        "2026-09",
        "Transporte",
        """
        3 Ônibus 10 Pix
        9 Ônibus 10 Pix
        14 Ônibus 10 Pix
        17 Ônibus 10 Pix
        23 Ônibus 10 Pix
        29 Ônibus 10 Pix
        12 Estacionamento 12 Débito
        26 Estacionamento 8 Débito
        """,
    ),
    *_small(
        "2026-09",
        "Lazer",
        """
        6 Sorvete 6 Pix
        13 Pipoca 6 Dinheiro
        20 Café 6 Débito
        """,
    ),
    *_small(
        "2026-09",
        "Pets",
        """
        2 Petiscos 12 Pix
        21 Petiscos 8 Pix
        """,
    ),
    *_small(
        "2026-10",
        "Mercado",
        """
        1 Padaria 9 Pix
        3 Padaria 12 Pix
        10 Padaria 14 Pix
        """,
    ),
    *_small(
        "2026-10",
        "Transporte",
        """
        1 Ônibus 10 Pix
        3 Estacionamento 12 Débito
        5 Pedágio 8 Débito
        10 Ônibus 12 Pix
        """,
    ),
    *_small(
        "2026-10",
        "Lazer",
        """
        3 Sorvete 18 Pix
        5 Café da tarde 16 Débito
        10 Livro usado 20 Dinheiro
        """,
    ),
    *_small(
        "2026-10",
        "Pets",
        """
        1 Areia da gata 28 Pix
        2 Petiscos 35 Pix
        5 Brinquedo da gata 15 Pix
        10 Sachês da gata 22 Débito
        """,
    ),
    *_small(
        "2026-10",
        "Saúde",
        """
        1 Vitaminas 17 Pix
        3 Curativos 11 Pix
        5 Protetor labial 14 Débito
        """,
    ),
    _expense("Ingresso do Lucas", "Outras", "Itaú", "60.00", "2026-09-12", person="Lucas"),
    _expense("Ferramentas do Pedro", "Outras", "Itaú", "85.00", "2026-10-09", person="Pedro"),
    _expense("Presente da Marina", "Outras", "Itaú", "120.00", "2026-10-17", person="Marina"),
    _installments("Ração", "Pets", "Itaú", "130.00", "2026-09-17", 3),
    _expense("Cinema", "Lazer", "Débito", "74.00", "2026-10-17"),
    _installments("Revisão do carro", "Transporte", "Nubank", "160.00", "2026-10-01", 3),
    _expense("Farmácia", "Saúde", "Itaú", "48.00", "2026-10-18"),
    _expense("Feira da semana", "Mercado", "Pix", "62.00", "2026-10-18"),
    *_monthly("Hortifruti", "Mercado", "Alelo", 9, "300 310 320 300 310 310 310 300 300 150"),
    *_monthly("Açougue", "Mercado", "Alelo", 14, "200 210 220 210 220 230 220 210 210 96"),
    *_monthly("Padaria", "Mercado", "Alelo", 16, "60 70 70 60 70 80 70 70 68 34"),
]

# By category. A new database already has the first two, with shorter names, and Meta: Casa.
GOALS: dict[str, Row] = {
    TRIP: {"name": "Viagem de férias", "target": "5000.00", "monthly": "200.00"},
    RESERVE: {"name": "Reserva de emergência", "target": "10000.00"},
    NOTEBOOK: {"name": "Notebook novo", "target": "3000.00"},
}
UNUSED_GOAL = "Meta: Casa"

# Color, closing day and due day.
CARDS = {
    "Itaú": ("orange", 23, 30),
    "Mercado Pago": ("yellow", 15, 22),
    "Nubank": ("purple", 8, 15),
    "Banco Exemplo": ("blue", 12, 20),
}
INACTIVE_CARDS = {"Banco Exemplo": date(2026, 8, 20)}
LIMITS = {
    "Casa": "1300.00",
    "Mercado": "700.00",
    "Transporte": "400.00",
    "Lazer": "300.00",
    "Pets": "250.00",
    "Saúde": "250.00",
}
VOUCHER = {
    "start_month": "2026-01",
    "opening_balance": "0.00",
    "monthly_credit": "600.00",
    "credit_day": 1,
}

# By description and month.
LATE = {("Energia", "2026-10")}
REFUNDS = {("Ingresso do Lucas", "2026-09"): date(2026, 10, 10)}
