"""Exact reading of the message. What can be computed is never left to the LLM."""

import re
import unicodedata
from datetime import date, timedelta
from decimal import Decimal

MONTHS = (
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)
_MONTH = "|".join(MONTHS).replace("ç", "[çc]")

_INSTALLMENTS = r"\s*(?:x(?![a-z])|vezes\b|parcelas?\b)"
_NUMBER = r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?"
_AMOUNT = re.compile(
    # Not a piece of a longer number, a date (05/12) or a day (dia 5).
    r"(?<![\d.,/])(?<!\bdia )"
    rf"(?P<number>{_NUMBER})"
    rf"(?!\d|[.,]\d|/\d|{_INSTALLMENTS}|\s+de\s+(?:{_MONTH}))"
    r"(?P<thousand>\s*(?:mil|k)\b)?",
    re.IGNORECASE,
)
_COUNT = re.compile(rf"(?<![\d.,/])(\d{{1,3}}){_INSTALLMENTS}", re.IGNORECASE)
_AFTER_COUNT = re.compile(rf"{_COUNT.pattern}\s*(?:de\s*)?(?:R\$\s*)?(?=\d)", re.IGNORECASE)

# These run on folded text: lowercase, without accents.
_SLASH_DATE = re.compile(r"(?<![\d.,/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])")
_WRITTEN_DATE = re.compile(rf"(?<![\d.,/])(\d{{1,2}}) de ({_MONTH})\b")
_DAY = re.compile(r"\bdia (\d{1,2})(?![\d/])")
_UNCLEAR_DATE = re.compile(
    r"\b(?:(?:segunda|terca|quarta|quinta|sexta)[- ]feira|sabado|domingo"
    r"|(?:n?a|nesta|essa|esta|ultima) (?:segunda|terca|quarta|quinta|sexta)(?! parcela)"
    r"|(?:semana|mes|ano) passad[oa]|dias atras)\b"
)
_TODAY_OR_BEFORE = re.compile(r"\b(?:hoje|anteontem|antes de ontem|ontem)\b")

type Span = tuple[int, int]


def fold(text: str) -> str:
    """Lowercase, without accents."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def mentions(text: str, term: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(fold(term))}(?!\w)", fold(text)) is not None


def find_amounts(text: str) -> list[Decimal]:
    """Numbers that can be money, in the Brazilian format."""
    amounts = []
    for match in _AMOUNT.finditer(text):
        number = match["number"]
        if "," in number or re.fullmatch(r"\d{1,3}(\.\d{3})+", number):
            number = number.replace(".", "").replace(",", ".")
        amounts.append(Decimal(number) * (1000 if match["thousand"] else 1))
    return amounts


def amount_spans(text: str) -> list[Span]:
    return [match.span() for match in _AMOUNT.finditer(text)]


def find_installments(text: str) -> set[int]:
    return {int(match[1]) for match in _COUNT.finditer(text)}


def installment_value(text: str) -> Decimal | None:
    """The amount right after the count, as in "3x de 100"."""
    match = _AFTER_COUNT.search(text)
    amount = _AMOUNT.match(text[match.end() :]) if match else None
    return find_amounts(amount[0])[0] if amount else None


def find_date(text: str, today: date) -> date | None:
    """The purchase date: today when the text has none, None when it cannot be read."""
    text = fold(text)
    if re.search(r"\b(?:anteontem|antes de ontem)\b", text):
        return today - timedelta(days=2)
    if re.search(r"\bontem\b", text):
        return today - timedelta(days=1)
    if match := _SLASH_DATE.search(text):
        day, month = int(match[1]), int(match[2])
        if match[3] is None:
            return _latest(day, month, today)
        year = int(match[3])
        try:
            return date(year if year > 99 else 2000 + year, month, day)
        except ValueError:
            return None
    if match := _WRITTEN_DATE.search(text):
        return _latest(int(match[1]), [fold(m) for m in MONTHS].index(match[2]) + 1, today)
    if match := _DAY.search(text):
        return _latest(int(match[1]), None, today)
    return None if _UNCLEAR_DATE.search(text) else today


def date_spans(text: str) -> list[Span]:
    """Where folded text mentions a date, readable or not. Parts of the same date are joined."""
    patterns = (_TODAY_OR_BEFORE, _SLASH_DATE, _WRITTEN_DATE, _DAY, _UNCLEAR_DATE)
    spans: list[Span] = []
    for start, end in sorted(m.span() for pattern in patterns for m in pattern.finditer(text)):
        if spans and not re.search(r"\w", text[spans[-1][1] : start]):
            spans[-1] = spans[-1][0], max(spans[-1][1], end)
        else:
            spans.append((start, end))
    return spans


def _latest(day: int, month: int | None, today: date) -> date | None:
    """The most recent date with this day, and month if given, that is not in the future."""
    # Eight years always include a February 29.
    for back in range(12 * 8 + 1):
        index = today.year * 12 + today.month - 1 - back
        year, candidate = index // 12, index % 12 + 1
        if month is not None and candidate != month:
            continue
        try:
            found = date(year, candidate, day)
        except ValueError:
            continue
        if found <= today:
            return found
    return None
