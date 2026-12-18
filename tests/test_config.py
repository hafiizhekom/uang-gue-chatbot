from app.config import Settings


def test_settings_loads_required_fields_and_defaults(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "bot-token")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "secret-token")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-key")
    monkeypatch.setenv("UANGGUE_API_BASE_URL", "http://localhost:8000")
    monkeypatch.setenv("UANGGUE_INTERNAL_TOKEN", "internal-token")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")

    settings = Settings(_env_file=None)

    assert settings.TELEGRAM_BOT_TOKEN == "bot-token"
    assert settings.TELEGRAM_WEBHOOK_SECRET == "secret-token"
    assert settings.GEMINI_API_KEY == "gemini-key"
    assert settings.GEMINI_MODEL == "gemini-3.5-flash-lite"
    assert settings.UANGGUE_API_BASE_URL == "http://localhost:8000"
    assert settings.UANGGUE_INTERNAL_TOKEN == "internal-token"
    assert settings.REDIS_URL == "redis://localhost:6379/0"
    assert settings.PENDING_TX_TTL_SECONDS == 300
    assert settings.USER_CONTEXT_TTL_SECONDS == 600
