from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest

from app.domain.enums import PaymentMethod
from app.parsing.batch import validate_batch
from app.parsing.interpreter import Interpreter
from app.parsing.prompt import MESSAGES, split_messages
from app.parsing.schema import (
    MAX_BATCH,
    ParsedBatch,
    ParsedExpense,
    ParsingError,
    RawBatch,
    RawItem,
    Reason,
)
from app.parsing.text import date_spans

TODAY = date(2026, 12, 30)
YESTERDAY = TODAY - timedelta(days=1)
PIX, DEBIT = PaymentMethod.PIX, PaymentMethod.DEBIT


def item(text: str, amount: str | None = None, **changes: Any) -> RawItem:
    return RawItem(
        **{
            "text": text,
            "intent": "expense",
            "description": text.partition(" ")[0],
            "category": "Outros",
            "payment_method": None,
            "amount": amount,
            "person": None,
            **changes,
        }
    )


def split(message: str, *items: RawItem) -> ParsedBatch:
    return validate_batch(RawBatch(expenses=list(items)), message, TODAY)


def refused(message: str, *items: RawItem) -> bool:
    with pytest.raises(ParsingError) as error:
        split(message, *items)
    return error.value.reason is Reason.MULTIPLE


def fields(batch: ParsedBatch, name: str) -> list[Any]:
    return [getattr(expense, name) for _, expense in batch.items]


MARKET, PHARMACY = item("mercado 50", "50"), item("farmácia 30", "30")


def test_payment_at_the_end_is_for_everyone() -> None:
    batch = split(
        "gasolina 120, pedágio 14 e lanche 30 no débito",
        item("gasolina 120", "120"),
        item("pedágio 14", "14"),
        item("lanche 30 no débito", "30"),
    )

    assert fields(batch, "amount") == [Decimal(120), Decimal(14), Decimal(30)]
    assert fields(batch, "payment_method") == [DEBIT] * 3
    assert fields(batch, "purchase_date") == [TODAY] * 3
    assert batch.failures == ()


@pytest.mark.parametrize(
    ("message", "payments", "dates"),
    [
        ("ontem mercado 50 e farmácia 30", [None, None], [YESTERDAY, YESTERDAY]),
        ("mercado 50 e farmácia 30 ontem", [None, None], [YESTERDAY, YESTERDAY]),
        ("No PIX: mercado 50 e farmácia 30", [PIX, PIX], [TODAY, TODAY]),
        ("mercado 50 e farmácia 30, tudo ontem no pix", [PIX, PIX], [YESTERDAY, YESTERDAY]),
        ("mercado 50 e farmacia  30", [None, None], [TODAY, TODAY]),
    ],
)
def test_shared_words_outside_the_items(message: str, payments: list, dates: list) -> None:
    batch = split(message, MARKET, PHARMACY)

    assert fields(batch, "payment_method") == payments
    assert fields(batch, "purchase_date") == dates


@pytest.mark.parametrize(
    ("first", "second", "payments", "dates"),
    [
        ("mercado 50 no pix", "farmácia 30", [PIX, None], [TODAY, TODAY]),
        ("mercado 50 ontem", "farmácia 30", [None, None], [YESTERDAY, TODAY]),
        ("mercado 50 no pix", "farmácia 30 no débito", [PIX, DEBIT], [TODAY, TODAY]),
        ("mercado 50 ontem", "farmácia 30 hoje", [None, None], [YESTERDAY, TODAY]),
    ],
)
def test_words_in_the_middle_are_for_one_item(
    first: str, second: str, payments: list, dates: list
) -> None:
    batch = split(f"{first} e {second}", item(first, "50"), item(second, "30"))

    assert fields(batch, "payment_method") == payments
    assert fields(batch, "purchase_date") == dates


@pytest.mark.parametrize(
    ("message", "items"),
    [
        ("mercado 50 e farmácia 30, total 80", [MARKET, PHARMACY]),
        ("mercado 50, padaria 9 e farmácia 30", [MARKET, PHARMACY]),
        ("mercado 50 e farmácia 30", [MARKET]),
        ("mercado 50 e farmácia 30", [MARKET, item("cinema 30", "30")]),
        ("mercado 50 e farmácia 30", [PHARMACY, MARKET]),
        ("mercado 50 e farmácia 30", [MARKET, MARKET, PHARMACY]),
        ("mercado 50 e farmácia 30", [MARKET, item("50 e farmácia 30", "30")]),
        (
            "mercado 50 e farmácia 30 e pão 5",
            [item("mercado 50 e farmácia 30", "50"), item("pão 5", "5")],
        ),
        ("mercado 50,90 e farmácia 30", [MARKET, PHARMACY]),
        ("mercado 50 mil e farmácia 30", [MARKET, PHARMACY]),
        ("mercado 50 em 3x e farmácia 30", [MARKET, PHARMACY]),
        ("mercado 50, no pix, farmácia 30", [MARKET, PHARMACY]),
        ("mercado 50, ontem farmácia 30", [MARKET, PHARMACY]),
        ("ontem mercado 50 e farmácia 30 anteontem", [MARKET, PHARMACY]),
        ("mercado 50 e farmácia 30", [MARKET, item("", "30")]),
        (
            "tênis 3x de 100 e pão 30 e bala 5",
            [item("tênis 3x de 100 e pão 30", "100"), item("bala 5", "5")],
        ),
    ],
)
def test_uncertain_split_is_refused(message: str, items: list[RawItem]) -> None:
    assert refused(message, *items)


def test_repeated_expenses_are_kept() -> None:
    batch = split("café 5, café 5", item("café 5", "5"), item("café 5", "5"))

    assert fields(batch, "amount") == [Decimal(5), Decimal(5)]


@pytest.mark.parametrize("shoes", ["tênis 300 em 3x", "tênis 300 em 3x de 100", "tênis 3x de 100"])
def test_installments_stay_with_their_item(shoes: str) -> None:
    amount = "100" if shoes == "tênis 3x de 100" else "300"
    batch = split(f"{shoes} e mercado 50 no nubank", item(shoes, amount), MARKET)

    assert fields(batch, "amount") == [Decimal(100), Decimal(50)]
    assert fields(batch, "total_months") == [3, None]


def test_person_is_not_shared() -> None:
    second = item("farmácia 30 pra minha mãe", "30", person="mãe")
    first = item("mercado 50", "50", person="mãe")
    batch = split("mercado 50 e farmácia 30 pra minha mãe", first, second)

    assert fields(batch, "person") == [None, "mãe"]


def test_partial_failure_keeps_the_others_in_place() -> None:
    batch = split(
        "recebi 200, mercado 50 na sexta e farmácia 30",
        item("recebi 200", "200", intent="other"),
        item("mercado 50 na sexta", "50"),
        PHARMACY,
    )

    assert [position for position, _ in batch.items] == [2]
    assert batch.failures == (
        ("recebi 200", Reason.NOT_EXPENSE),
        ("mercado 50 na sexta", Reason.DATE),
    )


def test_items_start_with_the_snippet_and_are_never_multiple() -> None:
    assert list(RawItem.model_json_schema()["properties"])[:2] == ["text", "intent"]
    with pytest.raises(ValueError):
        item("mercado 50", "50", intent="multiple")


def test_batch_size_is_limited() -> None:
    with pytest.raises(ValueError):
        RawBatch(expenses=[MARKET] * (MAX_BATCH + 1))


@pytest.mark.parametrize(
    ("text", "dates"),
    [
        ("mercado 50", []),
        ("hoje e anteontem", ["hoje", "anteontem"]),
        ("antes de ontem", ["antes de ontem"]),
        ("dia 5 de marco", ["dia 5 de marco"]),
        ("na sexta, 25/12 e no sabado", ["na sexta, 25/12", "sabado"]),
    ],
)
def test_date_spans(text: str, dates: list[str]) -> None:
    assert [text[start:end] for start, end in date_spans(text)] == dates


def answers(*contents: str) -> tuple[Any, list[str]]:
    """A client that answers in order, and the questions it got."""
    asked: list[str] = []

    class Client:
        async def extract(self, text: str) -> str:
            asked.append("extract")
            return contents[len(asked) - 1]

        async def split(self, text: str) -> str:
            asked.append("split")
            return contents[len(asked) - 1]

    return Client(), asked


MULTIPLE = MARKET.model_copy(update={"intent": "multiple"}).model_dump_json(exclude={"text"})
BOTH = RawBatch(expenses=[MARKET, PHARMACY]).model_dump_json()


async def test_only_several_expenses_need_a_second_question() -> None:
    client, asked = answers(MARKET.model_dump_json(exclude={"text"}))
    assert isinstance(await Interpreter(client).interpret("mercado 50", TODAY), ParsedExpense)
    assert asked == ["extract"]

    client, asked = answers(MULTIPLE, "não é json", BOTH)
    batch = await Interpreter(client).interpret("mercado cinquenta e farmácia trinta", TODAY)
    assert isinstance(batch, ParsedBatch)
    assert fields(batch, "amount") == [Decimal(50), Decimal(30)]
    assert asked == ["extract", "split", "split"]


async def test_gives_up_on_an_invalid_split() -> None:
    client, _ = answers(MULTIPLE, "{}", "{}")
    with pytest.raises(ParsingError) as error:
        await Interpreter(client).interpret("mercado 50 e farmácia 30", TODAY)
    assert error.value.reason is Reason.INVALID


def test_split_continues_the_first_question() -> None:
    messages = split_messages("mercado 50 e farmácia 30")

    assert messages[: len(MESSAGES)] == MESSAGES
    assert messages[len(MESSAGES)] == {"role": "user", "content": "mercado 50 e farmácia 30"}
    assert [m["role"] for m in messages[-2:]] == ["assistant", "user"]
