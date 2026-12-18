from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from google import genai
from redis.asyncio import Redis

from app.config import Settings, get_settings
from app.routers.chat import router as chat_router
from app.routers.webhook import router as webhook_router
from app.services.gemini import GeminiService
from app.services.state import StateService
from app.services.telegram import TelegramService
from app.services.uanggue_api import UangGueAPIService


def create_app(
    settings: Settings | None = None,
    state_service: StateService | None = None,
    telegram_service: TelegramService | None = None,
    uanggue_api: UangGueAPIService | None = None,
    gemini_service: GeminiService | None = None,
) -> FastAPI:
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        http_client = httpx.AsyncClient(timeout=15.0)
        redis_client = Redis.from_url(resolved_settings.REDIS_URL, decode_responses=True)

        app.state.settings = resolved_settings
        app.state.state_service = state_service or StateService(redis_client=redis_client)
        app.state.telegram_service = telegram_service or TelegramService(
            bot_token=resolved_settings.TELEGRAM_BOT_TOKEN,
            client=http_client,
        )
        app.state.uanggue_api = uanggue_api or UangGueAPIService(
            base_url=resolved_settings.UANGGUE_API_BASE_URL,
            internal_secret=resolved_settings.UANGGUE_INTERNAL_TOKEN,
            client=http_client,
        )
        app.state.gemini_service = gemini_service or GeminiService(
            client=genai.Client(api_key=resolved_settings.GEMINI_API_KEY),
            model=resolved_settings.GEMINI_MODEL,
        )

        try:
            yield
        finally:
            await http_client.aclose()
            await redis_client.aclose()

    app = FastAPI(title="uang-gue-bot", lifespan=lifespan)

    app.state.settings = resolved_settings
    if state_service is not None:
        app.state.state_service = state_service
    if telegram_service is not None:
        app.state.telegram_service = telegram_service
    if uanggue_api is not None:
        app.state.uanggue_api = uanggue_api
    if gemini_service is not None:
        app.state.gemini_service = gemini_service

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(webhook_router)
    app.include_router(chat_router)
    return app
