"""Measures the reading of real receipts, kept in a folder outside the repository:

python -m app.parsing.receipt_benchmark --model qwen3.5:4b --folder /receipts

The folder's expected.json lists the images. Each one has the file and either the amount and the
date, and maybe the caption, or the error, for those that must be refused.
"""

import argparse
import asyncio
import json
import statistics
import sys
import time
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

from app.config import Settings
from app.parsing.ollama import LLMUnavailable, OllamaClient
from app.parsing.receipt import ParsedReceipt, ReceiptError, ReceiptReader

MIN_READ = Decimal("0.8")
LABELS = {"right": "certo", "refused": "recusado", "wrong": "ERRADO"}


def score(
    case: dict[str, Any], actual: ParsedReceipt | ReceiptError
) -> Literal["right", "refused", "wrong"]:
    """Refusing a valid receipt is a nuisance. Accepting a wrong one is what must not happen."""
    if "error" in case:
        return "right" if isinstance(actual, ReceiptError) else "wrong"
    if isinstance(actual, ReceiptError):
        return "refused"
    expected = Decimal(case["amount"]), date.fromisoformat(case["date"])
    return "right" if (actual.expense.amount, actual.expense.purchase_date) == expected else "wrong"


async def run(reader: ReceiptReader, folder: Path, today: date) -> int:
    """Shows file names and results, never what is in the receipts."""
    cases = json.loads((folder / "expected.json").read_text(encoding="utf-8-sig"))
    times: list[float] = []
    results: list[tuple[bool, str]] = []
    for case in cases:
        image = (folder / case["file"]).read_bytes()
        start = time.perf_counter()
        actual: ParsedReceipt | ReceiptError
        try:
            actual = await reader.read(image, case.get("caption"), today)
            detail = "com ID" if actual.pix_id else "sem ID"
        except ReceiptError as error:
            actual, detail = error, error.reason.value
        times.append(time.perf_counter() - start)
        result = score(case, actual)
        results.append(("error" not in case, result))
        print(f"  {case['file']}: {LABELS[result]} ({detail}), {times[-1]:.1f} s", flush=True)

    valid = [result for is_valid, result in results if is_valid]
    refusable = [result for is_valid, result in results if not is_valid]
    wrong = sum(result == "wrong" for _, result in results)
    print(f"Comprovantes lidos: {valid.count('right')} de {len(valid)}")
    print(f"Imagens indevidas recusadas: {refusable.count('right')} de {len(refusable)}")
    print(f"Erros aceitos: {wrong}")
    if times:
        print(f"Tempo: mediana {statistics.median(times):.1f} s, pior {max(times):.1f} s")
    return int(wrong > 0 or not valid or Decimal(valid.count("right")) / len(valid) < MIN_READ)


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.parsing.receipt_benchmark")
    parser.add_argument("--model", required=True)
    parser.add_argument("--folder", type=Path, required=True)
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    parser.add_argument("--today", type=date.fromisoformat, default=today)
    args = parser.parse_args()
    reader = ReceiptReader(OllamaClient(Settings().llm_base_url, args.model))
    try:
        return asyncio.run(run(reader, args.folder, args.today))
    except LLMUnavailable as error:
        print(f"LLM indisponível: {error}.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
