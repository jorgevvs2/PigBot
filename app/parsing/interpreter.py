from datetime import date

from pydantic import ValidationError

from app.parsing.numbers import normalize_numbers
from app.parsing.ollama import OllamaClient
from app.parsing.schema import ParsedExpense, ParsingError, RawExpense, Reason, validate

MAX_TEXT_LENGTH = 500
ATTEMPTS = 2


class Interpreter:
    def __init__(self, client: OllamaClient) -> None:
        self._client = client

    async def interpret(self, text: str, today: date) -> ParsedExpense:
        """Raises ParsingError, or LLMUnavailable when the model cannot be reached."""
        if len(text) > MAX_TEXT_LENGTH:
            raise ParsingError(Reason.TOO_LONG)
        text = normalize_numbers(text)
        return validate(await self._extract(text), text, today)

    async def _extract(self, text: str) -> RawExpense:
        for _ in range(ATTEMPTS):
            try:
                return RawExpense.model_validate_json(await self._client.extract(text))
            except ValidationError:
                continue
        raise ParsingError(Reason.INVALID)
