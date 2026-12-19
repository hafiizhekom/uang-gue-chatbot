from typing import Any

import httpx

from app.schemas.transaction import TransactionCreatePayload, UserContext


class UangGueAPIService:
    def __init__(
        self,
        base_url: str,
        internal_secret: str,
        client: httpx.AsyncClient,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.internal_secret = internal_secret
        self.client = client

    def _headers(self) -> dict[str, str]:
        return {
            "X-Internal-Secret": self.internal_secret,
            "Accept": "application/json",
        }

    async def get_user_context(self, telegram_id: int) -> UserContext | None:
        response = await self.client.get(
            f"{self.base_url}/api/internal/telegram/context/{telegram_id}",
            headers=self._headers(),
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return UserContext.model_validate(response.json())

    async def create_transaction(
        self, payload: TransactionCreatePayload
    ) -> dict[str, Any]:
        response = await self.client.post(
            f"{self.base_url}/api/internal/telegram/transactions",
            headers=self._headers(),
            json=payload.model_dump(mode="json"),
        )
        response.raise_for_status()
        return response.json()

    async def verify_telegram_link(self, token: str, telegram_id: int) -> dict[str, Any] | None:
        response = await self.client.post(
            f"{self.base_url}/api/telegram/verify-link",
            headers=self._headers(),
            json={"token": token, "telegram_id": telegram_id},
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()

    async def extract_telegram_transaction(
        self,
        telegram_id: int,
        text: str,
        draft: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        response = await self.client.post(
            f"{self.base_url}/api/telegram/extract",
            headers=self._headers(),
            json={"telegram_id": telegram_id, "text": text, "draft": draft},
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()

    async def create_telegram_transaction(
        self,
        telegram_id: int,
        transaction: dict[str, Any],
    ) -> dict[str, Any]:
        response = await self.client.post(
            f"{self.base_url}/api/telegram/transactions",
            headers=self._headers(),
            json={"telegram_id": telegram_id, "transaction": transaction},
        )
        response.raise_for_status()
        return response.json()
