from collections.abc import Awaitable, Callable
from datetime import date

from pydantic import BaseModel, ValidationError

from app.parsing.batch import validate_batch
from app.parsing.numbers import normalize_numbers
from app.parsing.ollama import OllamaClient
from app.parsing.schema import (
    ParsedBatch,
    ParsedExpense,
    ParsingError,
    RawBatch,
    RawExpense,
    Reason,
    validate,
)

MAX_TEXT_LENGTH = 500
ATTEMPTS = 2


class Interpreter:
    def __init__(self, client: OllamaClient) -> None:
        self._client = client

    async def interpret(self, text: str, today: date) -> ParsedExpense | ParsedBatch:
        """Raises ParsingError, or LLMUnavailable when the model cannot be reached."""
        if len(text) > MAX_TEXT_LENGTH:
            raise ParsingError(Reason.TOO_LONG)
        text = normalize_numbers(text)
        raw = await self._ask(self._client.extract, text, RawExpense)
        if raw.intent != "multiple":
            return validate(raw, text, today)
        return validate_batch(await self._ask(self._client.split, text, RawBatch), text, today)

    async def _ask[T: BaseModel](
        self, question: Callable[[str], Awaitable[str]], text: str, answer: type[T]
    ) -> T:
        for _ in range(ATTEMPTS):
            try:
                return answer.model_validate_json(await question(text))
            except ValidationError:
                continue
        raise ParsingError(Reason.INVALID)
