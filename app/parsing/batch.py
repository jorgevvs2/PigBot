"""Checks how the LLM split a message with several expenses, so that none is lost or mixed up."""

import re
from datetime import date
from decimal import Decimal

from app.parsing.schema import (
    PAYMENT_TERMS,
    ParsedBatch,
    ParsedExpense,
    ParsingError,
    RawBatch,
    RawExpense,
    Reason,
    named_payments,
    validate,
)
from app.parsing.text import (
    Span,
    amount_spans,
    date_spans,
    find_amounts,
    find_installments,
    fold,
    installment_value,
    mentions,
)

CENT = Decimal("0.01")


def validate_batch(raw: RawBatch, text: str, today: date) -> ParsedBatch:
    """Raises ParsingError when the split is not reliable. A bad item only fails by itself."""
    message = fold(" ".join(text.split()))
    spans = _locate([item.text for item in raw.expenses], message)
    amounts = amount_spans(message)
    _check_amounts(message, spans, amounts)
    shared_date = _shared(date_spans(message), amounts)
    shared_payment = _shared(_payment_spans(message), amounts)
    _check_leftovers(message, spans, {shared_date, shared_payment})

    items: list[tuple[int, ParsedExpense]] = []
    failures: list[tuple[str, Reason]] = []
    for position, (item, (start, end)) in enumerate(zip(raw.expenses, spans, strict=True)):
        own = message[start:end]
        if shared_date and not date_spans(own):
            own += f" {message[slice(*shared_date)]}"
        if shared_payment and not named_payments(own):
            own += f" {message[slice(*shared_payment)]}"
        expense = RawExpense.model_validate(item.model_dump(exclude={"text"}))
        try:
            items.append((position, validate(expense, own, today)))
        except ParsingError as error:
            failures.append((item.text.strip(), error.reason))
    return ParsedBatch(tuple(items), tuple(failures))


def _locate(snippets: list[str], message: str) -> list[Span]:
    """Where each snippet is, in order and without overlapping."""
    spans: list[Span] = []
    position = 0
    for snippet in snippets:
        wanted = fold(" ".join(snippet.split())).strip(" .,;:")
        found = re.compile(rf"(?<!\w){re.escape(wanted)}(?!\w)").search(message, position)
        if not wanted or found is None:
            raise ParsingError(Reason.MULTIPLE)
        spans.append(found.span())
        position = found.end()
    if len(spans) < 2:
        raise ParsingError(Reason.MULTIPLE)
    return spans


def _check_amounts(message: str, spans: list[Span], amounts: list[Span]) -> None:
    """Every amount is inside an item, whole, and no item has the amounts of two."""
    inside = [[a for a in amounts if start <= a[0] and a[1] <= end] for start, end in spans]
    if sum(map(len, inside)) != len(amounts):
        raise ParsingError(Reason.MULTIPLE)
    for (start, end), found in zip(spans, inside, strict=True):
        if len(found) > 1 and not _is_total_and_installment(message[start:end]):
            raise ParsingError(Reason.MULTIPLE)


def _is_total_and_installment(text: str) -> bool:
    """As in "300 em 3x de 100"."""
    amounts, counts, each = find_amounts(text), find_installments(text), installment_value(text)
    if len(amounts) != 2 or len(counts) != 1 or each is None:
        return False
    [count] = counts
    return abs(sum(amounts) - each - each * count) <= CENT * count


def _shared(found: list[Span], amounts: list[Span]) -> Span | None:
    """Said only once, before the first amount or after the last one: it is for every item."""
    if len(found) != 1 or not amounts:
        return None
    [(start, end)] = found
    return found[0] if end <= amounts[0][0] or start >= amounts[-1][1] else None


def _check_leftovers(message: str, spans: list[Span], shared: set[Span | None]) -> None:
    """What is out of the items cannot change any of them, unless it is for all."""
    starts = [0, *(end for _, end in spans)]
    ends = [*(start for start, _ in spans), len(message)]
    for start, end in zip(starts, ends, strict=True):
        rest = message[start:end]
        if find_installments(rest) or mentions(rest, "cada"):
            raise ParsingError(Reason.MULTIPLE)
    for found in {*date_spans(message), *_payment_spans(message)} - shared:
        if not any(start <= found[0] and found[1] <= end for start, end in spans):
            raise ParsingError(Reason.MULTIPLE)


def _payment_spans(message: str) -> list[Span]:
    return sorted(
        match.span()
        for terms in PAYMENT_TERMS.values()
        for term in terms
        for match in re.finditer(rf"(?<!\w){re.escape(fold(term))}(?!\w)", message)
    )
