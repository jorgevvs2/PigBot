"""Speech to text on this machine. The audio stays in memory and is never written to disk."""

import logging
from collections.abc import Callable
from io import BytesIO
from threading import Lock, Timer
from typing import Any

logger = logging.getLogger("app.voice")

# Names the model would otherwise write in unexpected ways.
HINT = "Gastos em reais, pagos com Pix, Nubank, Itaú, Alelo, Mercado Pago, débito. iFood, Uber."


class TranscriptionUnavailable(Exception):
    """The message never includes what was said."""


def load_whisper(model: str, directory: str | None, device: str) -> Any:
    # Imported here because it is slow and only the bot with voice needs it.
    from faster_whisper import WhisperModel

    compute_type = "int8_float16" if device == "cuda" else "int8"
    return WhisperModel(model, device=device, compute_type=compute_type, download_root=directory)


class Transcriber:
    """Synchronous. The bot calls it in a thread, and one audio is transcribed at a time.

    With idle_seconds, the model leaves the memory after that long without use, and the next
    audio loads it again.
    """

    def __init__(
        self,
        model: str,
        directory: str | None,
        *,
        device: str = "cpu",
        idle_seconds: float | None = None,
        load_model: Callable[[str, str | None, str], Any] = load_whisper,
    ) -> None:
        self._name = model
        self._directory = directory
        self._device = device
        self._load_model = load_model
        self._model: Any = None
        self._lock = Lock()
        self._idle_seconds = idle_seconds
        self._timer: Timer | None = None

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        """Downloads the model the first time."""
        with self._lock:
            self._loaded()
            self._restart_timer()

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
            finally:
                self._restart_timer()

    def _restart_timer(self) -> None:
        """Called with the lock held."""
        if self._idle_seconds is None:
            return
        if self._timer:
            self._timer.cancel()
        timer = Timer(self._idle_seconds, lambda: self._unload(timer))
        # Does not hold the bot when it stops.
        timer.daemon = True
        self._timer = timer
        timer.start()

    def _unload(self, timer: Timer | None) -> None:
        with self._lock:
            # An audio may have arrived while this timer waited for the lock.
            if timer is not self._timer:
                return
            self._timer = None
            self._model = None
        logger.info("Modelo de voz fora da memória por falta de uso.")

    def _loaded(self) -> Any:
        if self._model is None:
            try:
                self._model = self._load_model(self._name, self._directory, self._device)
            except Exception as error:
                raise TranscriptionUnavailable(
                    f"modelo {self._name} não carregou ({type(error).__name__})"
                ) from None
        return self._model
