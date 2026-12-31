from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from app.domain.enums import Category, PaymentMethod
from app.parsing.receipt import (
    ParsedReceipt,
    RawReceipt,
    ReceiptError,
    ReceiptReason,
    check_kind,
    find_full_dates,
    find_money,
    find_pix_id,
    validate_receipt,
)

TODAY = date(2026, 12, 31)
PIX_ID = "E1823612020261230143512345678901"
TRANSCRIPT = f"""Comprovante de transferência
30 DEZ 2026 - 14:35:12
Valor
R$ 47,90
Destino
Nome
Padaria Bom Trigo Ltda
CNPJ 12.***.***/0001-**
Origem
Maria Exemplo da Silva
CPF ***.456.789-**
ID da transação
{PIX_ID}"""


def receipt(**changes: Any) -> RawReceipt:
    return RawReceipt(
        **{
            "amount": "R$ 47,90",
            "date": "2026-12-30",
            "recipient": "Padaria Bom Trigo Ltda",
            "category": "Alimentação",
            **changes,
        }
    )


def parse(
    transcript: str = TRANSCRIPT, caption: str | None = "almoço", **changes: Any
) -> ParsedReceipt:
    return validate_receipt(receipt(**changes), transcript, caption, TODAY)


def refusal(transcript: str = TRANSCRIPT, **changes: Any) -> ReceiptReason:
    with pytest.raises(ReceiptError) as error:
        parse(transcript, **changes)
    return error.value.reason


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("R$ 47,90", ["47.90"]),
        ("R$47,90", ["47.90"]),
        ("-R$ 47,90", ["47.90"]),
        ("R$\n1.234,56", ["1234.56"]),
        ("R$ 1.234", ["1234"]),
        ("R$ 50", ["50"]),
        ("8,05", ["8.05"]),
        ("Valor R$ 8,05.", ["8.05"]),
        ("R$ 0,00", ["0.00"]),
        ("CNPJ 12.345.678/0001-90", []),
        ("CPF 123.456.789-00", []),
        ("14:35:12", []),
        ("Agência 1234 Conta 56789-0", []),
        (PIX_ID, []),
    ],
)
def test_find_money(text: str, expected: list[str]) -> None:
    assert find_money(text) == [Decimal(amount) for amount in expected]


@pytest.mark.parametrize(
    "text",
    [
        "30 DEZ 2026",
        "30/12/2026",
        "30/12/26",
        "30-12-2026",
        "30.12.2026",
        "30/dez/2026",
        "30 dez. 2026, 14:35",
        "Quarta, 30 de dezembro de 2026",
        "2026-12-30",
    ],
)
def test_find_full_dates(text: str) -> None:
    assert find_full_dates(text) == {date(2026, 12, 30)}


@pytest.mark.parametrize("text", ["30 DEZ", "30/12", "31/02/2026", "CPF 123.456.789-00", PIX_ID])
def test_unusable_dates(text: str) -> None:
    assert find_full_dates(text) == set()


def test_find_pix_id() -> None:
    assert find_pix_id(TRANSCRIPT) == PIX_ID
    assert find_pix_id(f"{PIX_ID[:20]}\n{PIX_ID[20:]}\nOrigem") == PIX_ID
    assert find_pix_id(PIX_ID[:-1]) is None
    assert find_pix_id(PIX_ID[:-1] + "\nOrigem") is None
    assert find_pix_id(PIX_ID + "9") is None


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("VAZIO", "not_pix"),
        ("", "not_pix"),
        ("Nota fiscal R$ 10,00", "not_pix"),
        ("Pix recebido\nR$ 10,00", "received"),
        ("Pix\nVocê recebeu R$ 10,00", "received"),
        ("Transferência recebida\n" + PIX_ID, "received"),
        ("Pix agendado\nR$ 10,00", "scheduled"),
        ("Pix\nAgendado para 05/01/2027", "scheduled"),
    ],
)
def test_refused_kinds(text: str, reason: str) -> None:
    with pytest.raises(ReceiptError) as error:
        check_kind(text)
    assert error.value.reason == reason


@pytest.mark.parametrize(
    "text",
    [
        TRANSCRIPT,
        "Pix enviado\nQuem recebeu\nJoão",
        "Pix recebido por João",
        "Comprovante Pix\nRecebido por João",
    ],
)
def test_sent_pix_is_accepted(text: str) -> None:
    check_kind(text)


def test_caption_describes_the_expense() -> None:
    parsed = parse()

    expense = parsed.expense
    assert expense.description == "almoço"
    assert expense.category is Category.FOOD
    assert expense.payment_method is PaymentMethod.PIX
    assert expense.amount == Decimal("47.90")
    assert expense.purchase_date == date(2026, 12, 30)
    assert (expense.total_months, expense.person) == (None, None)
    assert parsed.recipient == "Padaria Bom Trigo Ltda"
    assert parsed.pix_id == PIX_ID
    assert parsed.other_amounts is False


@pytest.mark.parametrize("caption", [None, "  "])
def test_without_caption(caption: str | None) -> None:
    expense = parse(caption=caption).expense

    assert expense.description == "Padaria Bom Trigo Ltda"
    assert expense.category is None


def test_receipt_amount_wins() -> None:
    assert parse(caption="almoço 30").expense.amount == Decimal("47.90")


@pytest.mark.parametrize("amount", [None, "R$ 100,00", "R$ 47,90 R$ 5,00"])
def test_unread_amount_is_refused(amount: str | None) -> None:
    assert refusal(amount=amount) is ReceiptReason.UNREADABLE


def test_zero_is_refused() -> None:
    transcript = TRANSCRIPT.replace("47,90", "0,00")
    assert refusal(transcript, amount="R$ 0,00") is ReceiptReason.UNREADABLE


@pytest.mark.parametrize("day", [None, "ontem", "2026-12-29"])
def test_unread_date_is_refused(day: str | None) -> None:
    assert refusal(date=day) is ReceiptReason.UNREADABLE


def test_future_date_is_refused() -> None:
    transcript = TRANSCRIPT.replace("30 DEZ 2026", "05/01/2027")
    assert refusal(transcript, date="2027-01-05") is ReceiptReason.UNREADABLE


def test_invented_recipient_is_dropped() -> None:
    parsed = parse(caption=None, recipient="João Silva")

    assert parsed.recipient is None
    assert parsed.expense.description is None


def test_recipient_in_two_lines() -> None:
    transcript = TRANSCRIPT.replace("Bom Trigo", "Bom\nTrigo")
    assert parse(transcript, recipient="Padaria Bom\n\nTrigo Ltda").recipient == (
        "Padaria Bom Trigo Ltda"
    )


def test_endless_recipient_is_dropped() -> None:
    name = "a" * 201
    assert parse(f"{TRANSCRIPT}\n{name}", caption=None, recipient=name).recipient is None


@pytest.mark.parametrize(
    ("line", "expected"), [("Saldo R$ 912,33", True), ("Tarifa R$ 0,00", False), ("47,90", False)]
)
def test_warns_about_other_amounts(line: str, expected: bool) -> None:
    assert parse(f"{TRANSCRIPT}\n{line}").other_amounts is expected


def test_missing_pix_id() -> None:
    assert parse(TRANSCRIPT.replace(PIX_ID, "Pix")).pix_id is None


def test_validation_checks_the_kind() -> None:
    assert refusal("Pix recebido\n" + TRANSCRIPT) is ReceiptReason.RECEIVED
