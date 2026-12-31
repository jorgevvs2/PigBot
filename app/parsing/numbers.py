"""Turns numbers written in words into digits, as people say them out loud."""

import re

from app.parsing.text import fold

_UNITS = {
    "um": 1,
    "uma": 1,
    "dois": 2,
    "duas": 2,
    "tres": 3,
    "quatro": 4,
    "cinco": 5,
    "seis": 6,
    "sete": 7,
    "oito": 8,
    "nove": 9,
}
_TEENS = {
    "dez": 10,
    "onze": 11,
    "doze": 12,
    "treze": 13,
    "quatorze": 14,
    "catorze": 14,
    "quinze": 15,
    "dezesseis": 16,
    "dezessete": 17,
    "dezoito": 18,
    "dezenove": 19,
}
_TENS = {
    "vinte": 20,
    "trinta": 30,
    "quarenta": 40,
    "cinquenta": 50,
    "sessenta": 60,
    "setenta": 70,
    "oitenta": 80,
    "noventa": 90,
}
_HUNDREDS = {
    "cento": 100,
    **{
        f"{prefix}{ending}": value
        for prefix, value in (
            ("duzent", 200),
            ("trezent", 300),
            ("quatrocent", 400),
            ("quinhent", 500),
            ("seiscent", 600),
            ("setecent", 700),
            ("oitocent", 800),
            ("novecent", 900),
        )
        for ending in ("os", "as")
    },
}
_NUMBER_WORDS = {*_UNITS, *_TEENS, *_TENS, *_HUNDREDS, "cem", "mil"}
_COUNTED = r"(?:x\b|vez(?:es)?\b|parcelas?\b)"
_ONE_IS_A_NUMBER_BEFORE = {"real", "reais", "vez", "vezes", "parcela", "parcelas"}

_TOKEN = re.compile(r"[^\W\d_]+|\d+|[^\w\s]|_")
_MIXED_THOUSAND = re.compile(
    rf"(?<![\d.,])(\d{{1,3}}) mil(?: e)? (\d{{1,3}})\b(?![.,/]\d| {_COUNTED})", re.IGNORECASE
)
_REAIS_AND_CENTS = re.compile(
    r"(?<![\d.,])(\d+(?:\.\d{3})*) (reais|real) e "
    rf"(?:(\d{{1,2}}) centavos?\b|(\d{{2}})\b(?![.,/]\d| (?:{_COUNTED}|reais\b|mil\b)))",
    re.IGNORECASE,
)
_MONTH = r"(?:jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)"
# "189 e 90", but not whole thousands, days, dates or lists of numbers.
_VALUE_AND_CENTS = re.compile(
    r"(?<![\d.,/])(?<!\d e )(?<!\bdia )(?<!\bdias )(?!\d+\.?000\b)(\d+(?:\.\d{3})*) e "
    rf"(\d{{2}})\b(?![.,/]\d| (?:{_COUNTED}|mil\b|e \d|de {_MONTH}))",
    re.IGNORECASE,
)
_ONLY_CENTS = re.compile(r"(?<![\d.,])(\d{1,2}) centavos?\b", re.IGNORECASE)


def normalize_numbers(text: str) -> str:
    """Numbers said one after the other, such as "dois cinquenta", are left as they are."""
    tokens = list(_TOKEN.finditer(text))
    words = [fold(token[0]) for token in tokens]
    result: list[str] = []
    copied = position = 0
    while position < len(words):
        if words[position] not in _NUMBER_WORDS:
            position += 1
            continue
        written, end = _read(words, position)
        after_digits = position > 0 and words[position - 1].isdigit()
        if after_digits or (end < len(words) and words[end] in _NUMBER_WORDS):
            # Unclear: skip the whole sequence.
            while end < len(words) and words[end] in _NUMBER_WORDS:
                end += 1
            # In "2 mil e quinhentos", what comes after "mil e" is still read.
            position = position + 1 if after_digits else end
            continue
        alone = end == position + 1 and words[position] in ("um", "uma")
        if not alone or (end < len(words) and words[end] in _ONE_IS_A_NUMBER_BEFORE):
            result += [text[copied : tokens[position].start()], written]
            copied = tokens[end - 1].end()
        position = end
    return _join_parts("".join(result) + text[copied:])


def _join_parts(text: str) -> str:
    text = _MIXED_THOUSAND.sub(lambda m: str(int(m[1]) * 1000 + int(m[2])), text)
    text = _REAIS_AND_CENTS.sub(lambda m: f"{m[1]},{(m[3] or m[4]).zfill(2)} {m[2]}", text)
    text = _VALUE_AND_CENTS.sub(r"\1,\2", text)
    return _ONLY_CENTS.sub(lambda m: f"0,{m[1].zfill(2)}", text)


def _read(words: list[str], start: int) -> tuple[str, int]:
    """The longest number that starts here, written in digits, and where it ends."""
    if words[start] == "mil":
        value, end = 1, start
    else:
        value, end = _below_thousand(words, start)
    if _at(words, end) == "mil":
        value, end = value * 1000, end + 1
        rest = end + 1 if _at(words, end) == "e" else end
        if _at(words, rest) in _NUMBER_WORDS - {"mil"}:
            extra, end = _below_thousand(words, rest)
            value += extra

    is_day = start > 0 and words[start - 1] == "dia"
    if not is_day and _at(words, end) == "e" and _at(words, end + 1) in {**_TEENS, **_TENS}:
        cents, after = _below_hundred(words, end + 1)
        if not re.match(_COUNTED, _at(words, after)) and _at(words, after) != "mil":
            return f"{value},{cents:02d}", after
    return str(value), end


def _below_thousand(words: list[str], start: int) -> tuple[int, int]:
    word = words[start]
    if word == "cem":
        return 100, start + 1
    if word not in _HUNDREDS:
        return _below_hundred(words, start)
    if _at(words, start + 1) == "e" and _at(words, start + 2) in {**_UNITS, **_TEENS, **_TENS}:
        rest, end = _below_hundred(words, start + 2)
        return _HUNDREDS[word] + rest, end
    return _HUNDREDS[word], start + 1


def _below_hundred(words: list[str], start: int) -> tuple[int, int]:
    word = words[start]
    if word in _TENS and _at(words, start + 1) == "e" and _at(words, start + 2) in _UNITS:
        return _TENS[word] + _UNITS[words[start + 2]], start + 3
    return {**_UNITS, **_TEENS, **_TENS}[word], start + 1


def _at(words: list[str], index: int) -> str:
    return words[index] if index < len(words) else ""
