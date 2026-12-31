import json
from typing import Any

import aiohttp

from app.parsing.prompt import MESSAGES
from app.parsing.schema import RawExpense

TIMEOUT_SECONDS = 120.0


class LLMUnavailable(Exception):
    """The LLM did not answer. The message never includes the user's text."""


class OllamaClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        cpu_only: bool = False,
        timeout: float = TIMEOUT_SECONDS,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/api/chat"
        self._model = model
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        # num_predict stops a model that never closes the JSON.
        self._options: dict[str, Any] = {"temperature": 0, "num_ctx": 4096, "num_predict": 300}
        if cpu_only:
            self._options["num_gpu"] = 0

    async def extract(self, text: str) -> str:
        """The model's raw answer, which still has to be validated."""
        payload = {
            "model": self._model,
            "messages": [*MESSAGES, {"role": "user", "content": text}],
            "format": RawExpense.model_json_schema(),
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": self._options,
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
