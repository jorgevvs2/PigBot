"""Compares models on sample messages: python -m app.parsing.benchmark --model qwen3.5:4b"""

import argparse
import asyncio
import json
import statistics
import sys
import time
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.config import Settings
from app.parsing.interpreter import Interpreter
from app.parsing.ollama import LLMUnavailable, OllamaClient
from app.parsing.schema import ParsedBatch, ParsedExpense, ParsingError

CASES = Path(__file__).with_name("cases.json")
FIELDS = ("amount", "total_months", "category", "payment_method", "purchase_date", "person")


def outcome(case: dict[str, Any], today: date) -> dict[str, Any]:
    """The expected result. Fields left out of the case must come out empty, or as today."""
    expected = case["expected"]
    if "error" in expected:
        return {"error": expected["error"]}
    if "expenses" in expected:
        # Compared by position, as in "amount 2". The failures are compared by reason.
        items = [outcome({"expected": item}, today) for item in expected["expenses"]]
        return numbered(items) | {"failures": expected.get("failures", [])}
    values = {field: expected.get(field) for field in FIELDS}
    values["amount"] = Decimal(expected["amount"])
    values["purchase_date"] = date.fromisoformat(expected.get("purchase_date", str(today)))
    return values


def numbered(items: list[dict[str, Any]]) -> dict[str, Any]:
    return {f"{field} {n}": v for n, item in enumerate(items, 1) for field, v in item.items()}


def result(parsed: ParsedExpense | ParsedBatch) -> dict[str, Any]:
    if isinstance(parsed, ParsedExpense):
        return {field: getattr(parsed, field) for field in FIELDS}
    failures = [reason.value for _, reason in parsed.failures]
    return numbered([result(expense) for _, expense in parsed.items]) | {"failures": failures}


async def run(model: str, base_url: str, path: Path, today: date, cpu_only: bool) -> int:
    cases = json.loads(path.read_text(encoding="utf-8"))
    interpreter = Interpreter(OllamaClient(base_url, model, cpu_only=cpu_only))
    # Loads the model, so that the first case is not slower than the others.
    try:
        await interpreter.interpret("café 5", today)
    except ParsingError:
        pass

    times: list[float] = []
    right = 0
    wrong_fields: Counter[str] = Counter()
    for case in cases:
        expected = outcome(case, today)
        start = time.perf_counter()
        try:
            actual = result(await interpreter.interpret(case["text"], today))
        except ParsingError as error:
            actual = {"error": error.reason.value}
        times.append(time.perf_counter() - start)

        if expected.keys() != actual.keys():
            wrong = {"error": (summary(expected), summary(actual))}
        else:
            wrong = {k: (expected[k], actual[k]) for k in expected if expected[k] != actual[k]}
        right += not wrong
        for field, (wanted, got) in wrong.items():
            wrong_fields[field.split()[0]] += 1
            print(f"  {case['text']!r}: {field} esperado {wanted}, veio {got}")

    print(f"{model}: {right} de {len(cases)} mensagens certas")
    print("Erros por campo:", dict(wrong_fields) or "nenhum")
    print(f"Tempo: mediana {statistics.median(times):.1f} s, pior {max(times):.1f} s")
    return 0


def summary(values: dict[str, Any]) -> str:
    """For results of different kinds, such as an error instead of an expense."""
    if "error" in values:
        return str(values["error"])
    amounts = [str(value) for field, value in values.items() if field.startswith("amount")]
    return f"gastos de {', '.join(amounts)}"


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.parsing.benchmark")
    parser.add_argument("--model", required=True)
    parser.add_argument("--cpu", action="store_true", help="não usa a placa de vídeo")
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--today", type=date.fromisoformat, default=date(2026, 12, 30))
    args = parser.parse_args()
    try:
        return asyncio.run(
            run(args.model, Settings().llm_base_url, args.cases, args.today, args.cpu)
        )
    except LLMUnavailable as error:
        print(f"LLM indisponível: {error}.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
