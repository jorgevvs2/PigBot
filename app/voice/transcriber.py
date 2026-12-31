"""Speech to text on this machine. The audio stays in memory and is never written to disk."""

from collections.abc import Callable
from io import BytesIO
from threading import Lock
from typing import Any

# Names the model would otherwise write in unexpected ways.
HINT = "Gastos em reais, pagos com Pix, Nubank, Itaú, Alelo, Mercado Pago, débito. iFood, Uber."


class TranscriptionUnavailable(Exception):
    """The message never includes what was said."""


def load_whisper(model: str, directory: str | None) -> Any:
    # Imported here because it is slow and only the bot with voice needs it.
    from faster_whisper import WhisperModel

    return WhisperModel(model, device="cpu", compute_type="int8", download_root=directory)


class Transcriber:
    """Synchronous. The bot calls it in a thread, and one audio is transcribed at a time."""

    def __init__(
        self,
        model: str,
        directory: str | None,
        *,
        load_model: Callable[[str, str | None], Any] = load_whisper,
    ) -> None:
        self._name = model
        self._directory = directory
        self._load_model = load_model
        self._model: Any = None
        self._lock = Lock()

    def load(self) -> None:
        """Downloads the model the first time."""
        with self._lock:
            self._loaded()

    def transcribe(self, audio: bytes) -> str:
        """What was said, or an empty text when there is only silence."""
        with self._lock:
            model = self._loaded()
            try:
                segments, _ = model.transcribe(
                    BytesIO(audio),
                    language="pt",
                    initial_prompt=HINT,
                    vad_filter=True,
                    condition_on_previous_text=False,
                )
                return " ".join(" ".join(segment.text for segment in segments).split())
            except Exception as error:
                # The decoder and the model have no common error type.
                raise TranscriptionUnavailable(
                    f"falha ao transcrever ({type(error).__name__})"
                ) from None

    def _loaded(self) -> Any:
        if self._model is None:
            try:
                self._model = self._load_model(self._name, self._directory)
            except Exception as error:
                raise TranscriptionUnavailable(
                    f"modelo {self._name} não carregou ({type(error).__name__})"
                ) from None
        return self._model
