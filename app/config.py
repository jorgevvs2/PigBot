from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration, read from environment variables and the .env file.

    Fields are optional so that the app and the migrations can run before every
    integration is configured. Each integration must check the values it needs.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    telegram_bot_token: SecretStr | None = None
    telegram_webhook_secret: SecretStr | None = None
    # NoDecode: the value is a comma-separated list, not JSON.
    telegram_allowed_user_ids: Annotated[frozenset[int], NoDecode] = frozenset()

    llm_provider: str | None = None
    llm_api_key: SecretStr | None = None
    llm_model: str | None = None
    llm_base_url: str = "http://127.0.0.1:11434"

    # Voice messages. Without a model, the bot only understands text.
    whisper_model: str | None = None
    whisper_model_dir: str | None = None
    # "cuda" needs an NVIDIA GPU and the CUDA libraries, which the Docker image has.
    whisper_device: Literal["cpu", "cuda"] = "cpu"

    # Without use for this long, the models leave the memory until the next message.
    idle_minutes: int = Field(default=5, ge=1)

    database_url: SecretStr | None = None
    # Enable when the site is served over HTTPS.
    session_cookie_secure: bool = False

    @field_validator("telegram_allowed_user_ids", mode="before")
    @classmethod
    def split_user_ids(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value
