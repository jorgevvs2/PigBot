import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from aiohttp import web
from pydantic import ValidationError

from app.domain.enums import Category, EntryKind, PaymentMethod
from app.parsing.interpreter import MAX_TEXT_LENGTH, Interpreter
from app.parsing.ollama import MAX_SPLIT_TOKENS, LLMUnavailable, OllamaClient
from app.parsing.schema import ParsedExpense, ParsingError, RawBatch, RawExpense, Reason, validate
from app.parsing.text import find_amounts, find_date, find_installments, installment_value

TODAY = date(2026, 12, 30)


def raw(**changes: Any) -> RawExpense:
    return RawExpense(
        **{
            "intent": "expense",
            "description": "Mercado",
            "category": "Mercado",
            "payment_method": "Pix",
            "amount": "50",
            "person": None,
            **changes,
        }
    )


def parse(text: str = "mercado 50 no pix", **changes: Any) -> ParsedExpense:
    return validate(raw(**changes), text, TODAY)


def reason(text: str, **changes: Any) -> Reason:
    with pytest.raises(ParsingError) as error:
        parse(text, **changes)
    return error.value.reason


@pytest.mark.parametrize(
    ("text", "amounts"),
    [
        ("mercado 50", ["50"]),
        ("R$50,5 no pix.", ["50.5"]),
        ("pão 12,50, no pix", ["12.50"]),
        ("lanche 12.50", ["12.50"]),
        ("sofá 1.234,56", ["1234.56"]),
        ("sofá 1.234", ["1234"]),
        ("sofá 2 mil", ["2000"]),
        ("sofá 2,5k", ["2500"]),
        ("tênis 300 em 3x", ["300"]),
        ("3x100 tênis", ["100"]),
        ("tênis 3 parcelas de 100", ["100"]),
        ("mercado 50 dia 5", ["50"]),
        ("mercado 50 em 05/12", ["50"]),
        ("mercado 50 em 05/12/2026", ["50"]),
        ("mercado 50 em 15 de março", ["50"]),
        ("valor 1,500", []),
        ("mercado cinquenta", []),
    ],
)
def test_find_amounts(text: str, amounts: list[str]) -> None:
    assert find_amounts(text) == [Decimal(a) for a in amounts]


@pytest.mark.parametrize(
    ("text", "expected"),
    [("em 3x", {3}), ("3X100", {3}), ("em 10 vezes", {10}), ("12 parcelas", {12}), ("50", set())],
)
def test_find_installments(text: str, expected: set[int]) -> None:
    assert find_installments(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("3x de 100", "100"),
        ("3x100", "100"),
        ("12 parcelas de R$ 1.250,50", "1250.50"),
        ("300 em 3x de 100", "100"),
        ("300 em 3x", None),
        ("em 3x no nubank 300", None),
        ("300", None),
    ],
)
def test_installment_value(text: str, expected: str | None) -> None:
    assert installment_value(text) == (Decimal(expected) if expected else None)


@pytest.mark.parametrize(
    ("text", "today", "expected"),
    [
        ("mercado 50", TODAY, TODAY),
        ("mercado 50 hoje", TODAY, TODAY),
        ("mercado 50 ontem", date(2027, 1, 1), date(2026, 12, 31)),
        ("Anteontem mercado 50", date(2026, 3, 1), date(2026, 2, 27)),
        ("mercado 50 dia 5", TODAY, date(2026, 12, 5)),
        ("mercado 50 dia 30", TODAY, TODAY),
        ("mercado 50 dia 31", TODAY, date(2026, 10, 31)),
        ("mercado 50 dia 20", date(2027, 1, 3), date(2026, 12, 20)),
        ("mercado 50 28/12", date(2027, 1, 3), date(2026, 12, 28)),
        ("mercado 50 em 5 de março", TODAY, date(2026, 3, 5)),
        ("mercado 50 dia 5 de marco", TODAY, date(2026, 3, 5)),
        ("mercado 50 29/02", TODAY, date(2024, 2, 29)),
        ("mercado 50 05/12/25", TODAY, date(2025, 12, 5)),
        ("mercado 50 05/12/2025", TODAY, date(2025, 12, 5)),
        ("mercado 50 31/02", TODAY, None),
        ("mercado 50 31/02/2026", TODAY, None),
        ("mercado 50 semana passada", TODAY, None),
        ("mercado 50 na sexta", TODAY, None),
        ("mercado 50 terça-feira", TODAY, None),
        ("mercado 50 sábado", TODAY, None),
        ("paguei a segunda parcela, 50", TODAY, TODAY),
    ],
)
def test_find_date(text: str, today: date, expected: date | None) -> None:
    assert find_date(text, today) == expected


def test_single_expense() -> None:
    expense = parse()

    assert expense.kind is EntryKind.SINGLE
    assert expense.amount == Decimal("50")
    assert expense.category is Category.GROCERIES
    assert expense.payment_method is PaymentMethod.PIX
    assert expense.purchase_date == TODAY


@pytest.mark.parametrize(
    ("text", "amount", "unit"),
    [
        ("tênis 300 em 3x pix", "300", "100.00"),
        ("tênis 100 em 3x pix", "100", "33.33"),
        ("tênis 3x de 100 pix", "100", "100"),
        ("tênis 300 em 3x de 100", "300", "100"),
        ("tênis em 3x, 100 cada", "100", "100"),
    ],
)
def test_installment_amount(text: str, amount: str, unit: str) -> None:
    expense = parse(text, amount=amount)

    assert expense.kind is EntryKind.INSTALLMENT
    assert expense.amount == Decimal(unit)
    assert expense.total_months == 3


@pytest.mark.parametrize("amount", ["60", None, "cinquenta", "0"])
def test_amount_must_be_in_the_message(amount: str | None) -> None:
    assert reason("mercado 50 no pix", amount=amount) is Reason.AMOUNT


def test_zero_and_unsplittable_amounts_are_rejected() -> None:
    assert reason("mercado 0 no pix", amount="0") is Reason.AMOUNT
    assert reason("bala 0,01 em 3x", amount="0,01") is Reason.AMOUNT


@pytest.mark.parametrize("text", ["tênis 50 em 200x", "tênis 50 em 3x ou 4x"])
def test_unusable_installments_are_rejected(text: str) -> None:
    assert reason(text) is Reason.INSTALLMENTS


@pytest.mark.parametrize("category", ["Padaria", "Salário", "Meta: Casa"])
def test_category_outside_the_expense_list_is_rejected(category: str) -> None:
    with pytest.raises(ValidationError):
        raw(category=category)


def test_intent_reasons() -> None:
    assert reason("bom dia", intent="other") is Reason.NOT_EXPENSE
    assert reason("mercado 50 e luz 90", intent="multiple") is Reason.MULTIPLE


def test_unclear_date_is_rejected() -> None:
    assert reason("mercado 50 semana passada") is Reason.DATE


def test_person_must_be_in_the_message() -> None:
    assert parse(person="João").person is None
    assert parse("mercado 50 no pix para o joao", person="João").person == "João"
    assert parse("mercado 50 no pix", person="pix").person is None


def test_payment_must_be_in_the_message() -> None:
    assert parse("mercado 50").payment_method is None


@pytest.mark.parametrize(
    ("text", "answer", "payment"),
    [
        ("50 no debito", None, "Débito"),
        ("50 itau", "Pix", "Itaú"),
        ("50 no mercado pago", None, "Mercado Pago"),
        ("50 pix do nubank", "Pix", "Pix"),
        ("50 pix do nubank", "Alelo", None),
        ("outro livro 50", "Outro", None),
        ("50 no cartão", "Nubank", None),
    ],
)
def test_payment_is_read_from_the_message(
    text: str, answer: str | None, payment: str | None
) -> None:
    assert parse(text, payment_method=answer).payment_method == payment


def test_missing_category() -> None:
    assert parse(category=None).category is None


Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]


@pytest.fixture
async def serve() -> AsyncIterator[Callable[[Handler], Awaitable[str]]]:
    runners: list[web.AppRunner] = []

    async def start(handler: Handler) -> str:
        app = web.Application()
        app.router.add_post("/api/chat", handler)
        runner = web.AppRunner(app, shutdown_timeout=0)
        runners.append(runner)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        return f"http://127.0.0.1:{runner.addresses[0][1]}"

    yield start
    for runner in runners:
        await runner.cleanup()


def replies(*contents: str) -> tuple[Handler, list[dict[str, Any]]]:
    requests: list[dict[str, Any]] = []

    async def handler(request: web.Request) -> web.Response:
        requests.append(await request.json())
        content = contents[min(len(requests), len(contents)) - 1]
        return web.json_response({"message": {"role": "assistant", "content": content}})

    return handler, requests


async def test_interprets_with_the_schema(serve: Any) -> None:
    handler, requests = replies(raw().model_dump_json())
    client = OllamaClient(await serve(handler), "modelo", cpu_only=True)

    expense = await Interpreter(client).interpret("mercado 50 no pix", TODAY)

    assert expense.amount == Decimal("50")
    sent = requests[0]
    assert sent["model"] == "modelo"
    assert sent["format"] == RawExpense.model_json_schema()
    assert sent["stream"] is False
    assert sent["think"] is False
    assert sent["options"]["temperature"] == 0
    assert sent["options"]["num_gpu"] == 0
    assert sent["messages"][-1] == {"role": "user", "content": "mercado 50 no pix"}


async def test_the_model_leaves_the_memory_when_idle(serve: Any) -> None:
    handler, requests = replies("{}")
    await OllamaClient(await serve(handler), "modelo", idle_minutes=7).extract("oi")

    assert requests[0]["keep_alive"] == "7m"


async def test_split_uses_its_own_schema(serve: Any) -> None:
    handler, requests = replies("{}")
    await OllamaClient(await serve(handler), "modelo").split("mercado 50 e farmácia 30")

    assert requests[0]["format"] == RawBatch.model_json_schema()
    assert requests[0]["options"]["num_predict"] == MAX_SPLIT_TOKENS


async def test_numbers_in_words_reach_the_model_as_digits(serve: Any) -> None:
    handler, requests = replies(raw().model_dump_json())
    interpreter = Interpreter(OllamaClient(await serve(handler), "modelo"))

    expense = await interpreter.interpret("mercado cinquenta reais no pix", TODAY)

    assert expense.amount == Decimal("50")
    assert requests[0]["messages"][-1]["content"] == "mercado 50 reais no pix"


async def test_retries_an_invalid_answer_once(serve: Any) -> None:
    handler, requests = replies("não é json", raw().model_dump_json())
    interpreter = Interpreter(OllamaClient(await serve(handler), "modelo"))

    assert (await interpreter.interpret("mercado 50 no pix", TODAY)).amount == Decimal("50")
    assert len(requests) == 2


async def test_gives_up_after_two_invalid_answers(serve: Any) -> None:
    handler, requests = replies(json.dumps({"intent": "expense"}))
    interpreter = Interpreter(OllamaClient(await serve(handler), "modelo"))

    with pytest.raises(ParsingError) as error:
        await interpreter.interpret("mercado 50", TODAY)
    assert error.value.reason is Reason.INVALID
    assert len(requests) == 2


async def test_long_text_does_not_reach_the_model(serve: Any) -> None:
    handler, requests = replies("")
    interpreter = Interpreter(OllamaClient(await serve(handler), "modelo"))

    with pytest.raises(ParsingError) as error:
        await interpreter.interpret("a" * (MAX_TEXT_LENGTH + 1), TODAY)
    assert error.value.reason is Reason.TOO_LONG
    assert requests == []


@pytest.mark.parametrize("status", [404, 500])
async def test_http_error_is_unavailable(serve: Any, status: int) -> None:
    async def handler(request: web.Request) -> web.Response:
        return web.json_response({"error": "x"}, status=status)

    with pytest.raises(LLMUnavailable):
        await OllamaClient(await serve(handler), "modelo").extract("oi")


async def test_unexpected_body_is_unavailable(serve: Any) -> None:
    async def handler(request: web.Request) -> web.Response:
        return web.Response(text="<html>")

    with pytest.raises(LLMUnavailable):
        await OllamaClient(await serve(handler), "modelo").extract("oi")


async def test_timeout_is_unavailable(serve: Any) -> None:
    async def handler(request: web.Request) -> web.Response:
        await asyncio.sleep(0.5)
        return web.Response()

    with pytest.raises(LLMUnavailable):
        await OllamaClient(await serve(handler), "modelo", timeout=0.1).extract("oi")


async def test_refused_connection_is_unavailable() -> None:
    with pytest.raises(LLMUnavailable):
        await OllamaClient("http://127.0.0.1:1", "modelo").extract("oi")
