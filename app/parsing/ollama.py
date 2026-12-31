import base64
import json
from typing import Any

import aiohttp
from pydantic import BaseModel

from app.parsing.prompt import MESSAGES, split_messages
from app.parsing.receipt_prompt import TRANSCRIBE, RawReceipt, extract_question
from app.parsing.schema import RawBatch, RawExpense

TIMEOUT_SECONDS = 120.0
# Stops a model that never closes the JSON.
MAX_TOKENS = 300
MAX_SPLIT_TOKENS = 1000
MAX_TRANSCRIPT_TOKENS = 800


class LLMUnavailable(Exception):
    """The LLM did not answer. The message never includes the user's text."""


class IncompleteAnswer(Exception):
    """The answer reached the token limit, so its end is missing."""


class OllamaClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        cpu_only: bool = False,
        idle_minutes: int = 5,
        timeout: float = TIMEOUT_SECONDS,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/api/chat"
        self._model = model
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._keep_alive = f"{idle_minutes}m"
        self._options: dict[str, Any] = {"temperature": 0, "num_ctx": 4096}
        if cpu_only:
            self._options["num_gpu"] = 0

    async def extract(self, text: str) -> str:
        """The model's raw answer, which still has to be validated."""
        messages = [*MESSAGES, {"role": "user", "content": text}]
        return (await self._chat(messages, RawExpense, MAX_TOKENS))[0]

    async def split(self, text: str) -> str:
        """The same, for a message with several expenses."""
        return (await self._chat(split_messages(text), RawBatch, MAX_SPLIT_TOKENS))[0]

    async def transcribe_receipt(self, image: bytes) -> str:
        """All the text in the image. Raises IncompleteAnswer when there is too much of it."""
        messages = [_with_image(TRANSCRIBE, image)]
        transcript, end = await self._chat(messages, None, MAX_TRANSCRIPT_TOKENS)
        if end == "length":
            raise IncompleteAnswer
        return transcript

    async def extract_receipt(self, image: bytes, caption: str | None) -> str:
        """Like extract. It does not see the transcript, which is what checks it."""
        messages = [_with_image(extract_question(caption), image)]
        return (await self._chat(messages, RawReceipt, MAX_TOKENS))[0]

    async def _chat(
        self, messages: list[dict[str, Any]], answer: type[BaseModel] | None, max_tokens: int
    ) -> tuple[str, str | None]:
        """The answer and why it ended. Without a model to follow, the answer is plain text."""
        payload = {
            "model": self._model,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": self._keep_alive,
            "options": {**self._options, "num_predict": max_tokens},
        }
        if answer is not None:
            payload["format"] = answer.model_json_schema()
        try:
            async with (
                aiohttp.ClientSession(timeout=self._timeout) as session,
                session.post(self._url, json=payload) as response,
            ):
                if response.status == 404:
                    raise LLMUnavailable(f"modelo {self._model} não encontrado no Ollama")
                if response.status != 200:
                    raise LLMUnavailable(f"o Ollama respondeu HTTP {response.status}")
                body = json.loads(await response.text())
                return str(body["message"]["content"]), body.get("done_reason")
        except TimeoutError:
            raise LLMUnavailable("tempo esgotado") from None
        except aiohttp.ClientError as error:
            raise LLMUnavailable(f"falha de conexão ({type(error).__name__})") from None
        except (ValueError, KeyError, TypeError):
            raise LLMUnavailable("resposta inesperada do Ollama") from None


def _with_image(question: str, image: bytes) -> dict[str, Any]:
    return {
        "role": "user",
        "content": question,
        "images": [base64.b64encode(image).decode("ascii")],
    }
