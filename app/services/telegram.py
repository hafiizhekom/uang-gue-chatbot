from typing import Any

import httpx


class TelegramService:
    def __init__(self, bot_token: str, client: httpx.AsyncClient) -> None:
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        self.client = client

    async def send_message(
        self,
        chat_id: int,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> None:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup

        response = await self.client.post(f"{self.base_url}/sendMessage", json=payload)
        response.raise_for_status()

    async def answer_callback_query(
        self,
        callback_query_id: str,
        text: str | None = None,
    ) -> None:
        payload: dict[str, Any] = {"callback_query_id": callback_query_id}
        if text is not None:
            payload["text"] = text

        response = await self.client.post(
            f"{self.base_url}/answerCallbackQuery",
            json=payload,
        )
        response.raise_for_status()
