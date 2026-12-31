import json
from typing import Any

import aiohttp
from pydantic import BaseModel

from app.parsing.prompt import MESSAGES, split_messages
from app.parsing.schema import RawBatch, RawExpense

TIMEOUT_SECONDS = 120.0
# Stops a model that never closes the JSON.
MAX_TOKENS = 300
MAX_SPLIT_TOKENS = 1000


class LLMUnavailable(Exception):
    """The LLM did not answer. The message never includes the user's text."""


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
        return await self._chat(messages, RawExpense, MAX_TOKENS)

    async def split(self, text: str) -> str:
        """The same, for a message with several expenses."""
        return await self._chat(split_messages(text), RawBatch, MAX_SPLIT_TOKENS)

    async def _chat(
        self, messages: list[dict[str, str]], answer: type[BaseModel], max_tokens: int
    ) -> str:
        payload = {
            "model": self._model,
            "messages": messages,
            "format": answer.model_json_schema(),
            "stream": False,
            "think": False,
            "keep_alive": self._keep_alive,
            "options": {**self._options, "num_predict": max_tokens},
        }
        try:
            async with (
                aiohttp.ClientSession(timeout=self._timeout) as session,
                session.post(self._url, json=payload) as response,
            ):
                if response.status == 404:
                    raise LLMUnavailable(f"modelo {self._model} não encontrado no Ollama")
                if response.status != 200:
                    raise LLMUnavailable(f"o Ollama respondeu HTTP {response.status}")
                return str(json.loads(await response.text())["message"]["content"])
        except TimeoutError:
            raise LLMUnavailable("tempo esgotado") from None
        except aiohttp.ClientError as error:
            raise LLMUnavailable(f"falha de conexão ({type(error).__name__})") from None
        except (ValueError, KeyError, TypeError):
            raise LLMUnavailable("resposta inesperada do Ollama") from None
