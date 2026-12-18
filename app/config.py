from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    TELEGRAM_BOT_TOKEN: str
    TELEGRAM_WEBHOOK_SECRET: str
    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    UANGGUE_API_BASE_URL: str
    UANGGUE_INTERNAL_TOKEN: str

    REDIS_URL: str = "redis://redis:6379/0"
    PENDING_TX_TTL_SECONDS: int = 300
    USER_CONTEXT_TTL_SECONDS: int = 600

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
