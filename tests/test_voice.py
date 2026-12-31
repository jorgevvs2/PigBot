import logging
import wave
from collections.abc import Iterator
from io import BytesIO
from types import SimpleNamespace
from typing import Any

import pytest

from app.voice.transcriber import Transcriber, TranscriptionUnavailable


class FakeModel:
    def __init__(self, *texts: str, error: Exception | None = None) -> None:
        self.texts = texts
        self.error = error
        self.calls: list[tuple[bytes, dict[str, Any]]] = []

    def transcribe(self, audio: BytesIO, **options: Any) -> tuple[Iterator[Any], None]:
        self.calls.append((audio.read(), options))

        def segments() -> Iterator[Any]:
            # The real library also fails only when the segments are read.
            if self.error:
                raise self.error
            yield from (SimpleNamespace(text=text) for text in self.texts)

        return segments(), None


def transcriber(model: FakeModel) -> Transcriber:
    return Transcriber("small", None, load_model=lambda name, directory: model)


def test_joins_the_segments() -> None:
    model = FakeModel(" Mercado 50 reais", "  no Pix. ")

    assert transcriber(model).transcribe(b"audio") == "Mercado 50 reais no Pix."
    [(audio, options)] = model.calls
    assert audio == b"audio"
    assert options["language"] == "pt"
    assert options["vad_filter"] is True


def test_silence_is_empty() -> None:
    assert transcriber(FakeModel()).transcribe(b"audio") == ""


def test_loads_the_model_once() -> None:
    loaded: list[tuple[str, str | None]] = []

    def load(name: str, directory: str | None) -> FakeModel:
        loaded.append((name, directory))
        return FakeModel("oi")

    voice = Transcriber("small", "/models", load_model=load)
    voice.load()
    voice.transcribe(b"1")
    voice.transcribe(b"2")

    assert loaded == [("small", "/models")]


def test_broken_audio_is_unavailable() -> None:
    with pytest.raises(TranscriptionUnavailable):
        transcriber(FakeModel(error=ValueError("invalid data"))).transcribe(b"x")


def test_failed_load_can_be_retried() -> None:
    attempts = 0

    def load(name: str, directory: str | None) -> FakeModel:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise OSError("no network")
        return FakeModel("oi")

    voice = Transcriber("small", None, load_model=load)
    with pytest.raises(TranscriptionUnavailable):
        voice.transcribe(b"1")
    assert voice.transcribe(b"2") == "oi"


def test_transcription_is_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    transcriber(FakeModel("segredo")).transcribe(b"audio")

    assert "segredo" not in caplog.text


def test_the_real_library_reads_audio_from_memory() -> None:
    """Catches versions of PyAV that faster-whisper cannot use."""
    audio = pytest.importorskip("faster_whisper.audio")
    file = BytesIO()
    with wave.open(file, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(16000)
        sound.writeframes(bytes(2 * 16000))
    file.seek(0)

    assert len(audio.decode_audio(file)) == 16000
