import base64
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from aiohttp import web

from app.domain.enums import Category, PaymentMethod
from app.parsing.ollama import LLMUnavailable, OllamaClient
from app.parsing.receipt import (
    MAX_CAPTION_LENGTH,
    ParsedReceipt,
    RawReceipt,
    ReceiptError,
    ReceiptReader,
    ReceiptReason,
    check_kind,
    find_full_dates,
    find_money,
    find_pix_id,
    validate_receipt,
)
from tests.ollama_server import replies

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
        # Cents in small raised type must not disappear.
        ("R$ 47⁹⁰", []),
        ("R$ 1.234⁵⁶", []),
        ("R$ 47 90", []),
        ("R$ 47, 90", []),
        ("R$ 47\n90", []),
        ("R$ 47\n,90", []),
        ("R$ 50\n30/12/2026", ["50"]),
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


@pytest.mark.parametrize("following", ["R$ 47,90", "A conta", "Ao valor", "Nome"])
def test_short_pix_id_does_not_borrow_from_the_next_line(following: str) -> None:
    borrowed = following.split()[0].rstrip("$")
    assert find_pix_id(f"{PIX_ID[: 32 - len(borrowed)]}\n{following}") is None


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
        ("Transferência Pix recebida", "received"),
        ("Pix\nrecebido", "received"),
        ("Pix\nVocê\nrecebeu", "received"),
        ("Pix - Recebido", "received"),
        ("Transferência via Pix recebida", "received"),
        ("Pagamento recebido\nPix", "received"),
        ("Recebimento de Pix", "received"),
        ("Comprovante de recebimento\nPix", "received"),
        ("Recebido via Pix", "received"),
        ("João te enviou um Pix", "received"),
        ("João enviou um Pix para você", "received"),
        ("Comprovante de agendamento\nPix", "scheduled"),
        ("Agendamento Pix", "scheduled"),
        ("Pagamento agendado\nPix", "scheduled"),
        ("Transferência Pix agendada", "scheduled"),
        ("Pix\nAgendada para 05/01", "scheduled"),
        ("Pix\nagendado", "scheduled"),
        ("Pix\nSituação: Agendado", "scheduled"),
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
        "Pix recebido\npor João",
        "Pix recebido pelo destinatário",
        "Você enviou um Pix\nPara João",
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


async def read(url: str, caption: str | None = "almoço") -> ParsedReceipt:
    return await ReceiptReader(OllamaClient(url, "modelo")).read(b"foto", caption, TODAY)


async def refused(url: str, **options: Any) -> ReceiptReason:
    with pytest.raises(ReceiptError) as error:
        await read(url, **options)
    return error.value.reason


async def test_reads_the_image_twice(serve: Any) -> None:
    handler, requests = replies(TRANSCRIPT, receipt().model_dump_json())

    parsed = await read(await serve(handler))

    assert parsed.expense.amount == Decimal("47.90")
    transcribe, extract = requests
    image = base64.b64encode(b"foto").decode()
    assert transcribe["messages"][-1]["images"] == [image]
    assert extract["messages"][-1]["images"] == [image]
    assert "format" not in transcribe
    assert extract["format"] == RawReceipt.model_json_schema()
    assert "almoço" not in str(transcribe["messages"])
    assert "almoço" in extract["messages"][-1]["content"]
    # Otherwise the second reading would only repeat the first.
    assert "47,90" not in str(extract["messages"])


async def test_without_caption_the_question_has_none(serve: Any) -> None:
    handler, requests = replies(TRANSCRIPT, receipt().model_dump_json())
    await read(await serve(handler), caption=None)

    assert "Legenda escrita" not in requests[1]["messages"][-1]["content"]


async def test_blank_image_stops_after_the_transcript(serve: Any) -> None:
    handler, requests = replies("VAZIO")

    assert await refused(await serve(handler)) is ReceiptReason.NOT_PIX
    assert len(requests) == 1


async def test_invented_receipt_is_refused(serve: Any) -> None:
    handler, _ = replies(TRANSCRIPT, receipt(amount="R$ 100,00").model_dump_json())

    assert await refused(await serve(handler)) is ReceiptReason.UNREADABLE


async def test_retries_an_invalid_extraction_once(serve: Any) -> None:
    handler, requests = replies(TRANSCRIPT, "{", receipt().model_dump_json())

    assert (await read(await serve(handler))).expense.amount == Decimal("47.90")
    assert len(requests) == 3


async def test_two_invalid_extractions(serve: Any) -> None:
    handler, requests = replies(TRANSCRIPT, "{")

    assert await refused(await serve(handler)) is ReceiptReason.UNREADABLE
    assert len(requests) == 3


async def test_cut_transcript_is_unreadable(serve: Any) -> None:
    handler, requests = replies(TRANSCRIPT, done_reason="length")

    assert await refused(await serve(handler)) is ReceiptReason.UNREADABLE
    assert len(requests) == 1


async def test_long_caption_does_not_reach_the_model(serve: Any) -> None:
    handler, requests = replies("")

    caption = "a" * (MAX_CAPTION_LENGTH + 1)
    assert await refused(await serve(handler), caption=caption) is ReceiptReason.CAPTION_TOO_LONG
    assert requests == []


async def test_model_without_vision_is_unavailable(serve: Any) -> None:
    async def handler(request: web.Request) -> web.Response:
        return web.json_response({"error": "x"}, status=400)

    with pytest.raises(LLMUnavailable):
        await read(await serve(handler))
