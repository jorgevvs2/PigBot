import logging
import time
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
    return Transcriber("small", None, load_model=lambda name, directory, device: model)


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
    loaded: list[tuple[str, str | None, str]] = []

    def load(name: str, directory: str | None, device: str) -> FakeModel:
        loaded.append((name, directory, device))
        return FakeModel("oi")

    voice = Transcriber("small", "/models", device="cuda", load_model=load)
    voice.load()
    voice.transcribe(b"1")
    voice.transcribe(b"2")

    assert loaded == [("small", "/models", "cuda")]


def counting(texts: list[str], loads: list[str]) -> Any:
    def load(name: str, directory: str | None, device: str) -> FakeModel:
        loads.append(name)
        return FakeModel(*texts)

    return load


def wait_until_unloaded(voice: Transcriber) -> None:
    deadline = time.monotonic() + 5
    while voice.loaded and time.monotonic() < deadline:
        time.sleep(0.01)
    assert not voice.loaded


def test_idle_model_is_unloaded_and_loaded_again() -> None:
    loads: list[str] = []
    voice = Transcriber("small", None, idle_seconds=0.05, load_model=counting(["oi"], loads))

    assert voice.transcribe(b"1") == "oi"
    wait_until_unloaded(voice)
    assert voice.transcribe(b"2") == "oi"

    assert loads == ["small", "small"]


def test_model_loaded_at_startup_is_also_unloaded() -> None:
    voice = Transcriber("small", None, idle_seconds=0.05, load_model=counting(["oi"], []))
    voice.load()

    wait_until_unloaded(voice)


def test_recent_use_keeps_the_model() -> None:
    voice = Transcriber("small", None, idle_seconds=60, load_model=counting(["oi"], []))
    voice.transcribe(b"1")
    first = voice._timer
    voice.transcribe(b"2")

    # A timer that was already firing when the second audio arrived.
    voice._unload(first)

    assert voice.loaded


def test_without_idle_time_the_model_stays() -> None:
    voice = Transcriber("small", None, load_model=counting(["oi"], []))
    voice.transcribe(b"1")

    assert voice._timer is None
    assert voice.loaded


def test_broken_audio_is_unavailable() -> None:
    with pytest.raises(TranscriptionUnavailable):
        transcriber(FakeModel(error=ValueError("invalid data"))).transcribe(b"x")


def test_failed_load_can_be_retried() -> None:
    attempts = 0

    def load(name: str, directory: str | None, device: str) -> FakeModel:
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
