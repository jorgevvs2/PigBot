"""Compares transcription models: python -m app.voice.benchmark --model small --cases folder

The folder has the audio files and a cases.json: a list with "file", "said" and, when they were
said, "amounts", "installments" and "payment_method".
"""

import argparse
import json
import statistics
import sys
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.config import Settings
from app.parsing.numbers import normalize_numbers
from app.parsing.schema import named_payments
from app.parsing.text import find_amounts, find_installments
from app.voice.transcriber import Transcriber, TranscriptionUnavailable


def facts(transcript: str) -> dict[str, Any]:
    """What must be heard right for the expense to be right."""
    text = normalize_numbers(transcript)
    return {
        "amounts": find_amounts(text),
        "installments": sorted(find_installments(text)),
        "payment_method": [method.value for method in named_payments(text)],
    }


def expected_facts(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "amounts": [Decimal(amount) for amount in case.get("amounts", [])],
        "installments": case.get("installments", []),
        "payment_method": case.get("payment_method", []),
    }


def peak_memory_mb() -> int | None:
    if sys.platform == "win32":
        return None
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024


def run(model: str, directory: str | None, folder: Path, device: str) -> int:
    cases = json.loads((folder / "cases.json").read_text(encoding="utf-8"))
    transcriber = Transcriber(model, directory, device=device)
    start = time.perf_counter()
    transcriber.load()
    print(f"{model}: carregado em {time.perf_counter() - start:.1f} s, com download se preciso")

    right = 0
    times = []
    for case in cases:
        audio = (folder / case["file"]).read_bytes()
        start = time.perf_counter()
        transcript = transcriber.transcribe(audio)
        times.append(time.perf_counter() - start)
        expected, actual = expected_facts(case), facts(transcript)
        wrong = [name for name in expected if expected[name] != actual[name]]
        right += not wrong
        if wrong:
            print(f"  {case['file']} ({', '.join(wrong)})")
            print(f"    dito:   {case['said']}\n    ouvido: {transcript}")
    print(f"{model}: {right} de {len(cases)} áudios com os dados certos")
    print(f"Tempo: mediana {statistics.median(times):.1f} s, pior {max(times):.1f} s")
    if memory := peak_memory_mb():
        print(f"Pico de memória: {memory} MB")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.voice.benchmark")
    parser.add_argument("--model", required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--cpu", action="store_true", help="não usa a placa de vídeo")
    args = parser.parse_args()
    settings = Settings()
    device = "cpu" if args.cpu else settings.whisper_device
    try:
        return run(args.model, settings.whisper_model_dir, args.cases, device)
    except (TranscriptionUnavailable, OSError) as error:
        print(f"Não foi possível comparar: {error}.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
