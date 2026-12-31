import pytest
from pydantic import ValidationError

from app.config import Settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def load_settings() -> Settings:
    # Ignore the developer's local .env so the tests are deterministic.
    return Settings(_env_file=None)


def test_reads_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    database_url = "postgresql+psycopg://user:pass@localhost:5432/db"
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "bot-token")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "webhook-secret")
    monkeypatch.setenv("TELEGRAM_ALLOWED_USER_IDS", "111, 222")
    monkeypatch.setenv("LLM_PROVIDER", "provider")
    monkeypatch.setenv("LLM_API_KEY", "api-key")
    monkeypatch.setenv("LLM_MODEL", "model")
    monkeypatch.setenv("DATABASE_URL", database_url)

    settings = load_settings()

    assert settings.telegram_bot_token.get_secret_value() == "bot-token"
    assert settings.telegram_webhook_secret.get_secret_value() == "webhook-secret"
    assert settings.telegram_allowed_user_ids == {111, 222}
    assert settings.llm_provider == "provider"
    assert settings.llm_api_key.get_secret_value() == "api-key"
    assert settings.llm_model == "model"
    assert settings.database_url.get_secret_value() == database_url


def test_empty_values_are_treated_as_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setenv("TELEGRAM_ALLOWED_USER_IDS", "")
    monkeypatch.setenv("LLM_BASE_URL", "")

    settings = load_settings()

    assert settings.telegram_bot_token is None
    assert settings.llm_base_url == "http://127.0.0.1:11434"
    assert settings.telegram_allowed_user_ids == frozenset()


def test_rejects_non_numeric_user_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_ALLOWED_USER_IDS", "111,abc")

    with pytest.raises(ValidationError):
        load_settings()


def test_secrets_are_not_exposed_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "bot-token")

    assert "bot-token" not in repr(load_settings())
