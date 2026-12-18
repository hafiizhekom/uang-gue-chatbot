from datetime import date
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.schemas.transaction import TransactionCreatePayload, UserContext
from app.services.telegram import TelegramService
from app.services.uanggue_api import UangGueAPIService


@pytest.mark.asyncio
async def test_telegram_send_message_with_inline_keyboard():
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_response = MagicMock(spec=httpx.Response)
    mock_response.raise_for_status = MagicMock()
    mock_client.post.return_value = mock_response

    service = TelegramService(bot_token="test-token", client=mock_client)
    keyboard = [
        [
            {"text": "✅ Simpan", "callback_data": "confirm:tx-1"},
            {"text": "❌ Batal", "callback_data": "cancel:tx-1"},
        ]
    ]

    await service.send_message(
        chat_id=12345,
        text="Konfirmasi transaksi?",
        reply_markup={"inline_keyboard": keyboard},
    )

    mock_client.post.assert_awaited_once_with(
        "https://api.telegram.org/bottest-token/sendMessage",
        json={
            "chat_id": 12345,
            "text": "Konfirmasi transaksi?",
            "reply_markup": {"inline_keyboard": keyboard},
        },
    )


@pytest.mark.asyncio
async def test_uanggue_api_get_user_context_200_and_404():
    mock_client = AsyncMock(spec=httpx.AsyncClient)

    ok_response = MagicMock(spec=httpx.Response)
    ok_response.status_code = 200
    ok_response.json.return_value = {
        "user_id": 10,
        "categories": [{"id": 1, "name": "Makanan"}],
        "wallets": [{"id": 2, "name": "GoPay"}],
    }
    ok_response.raise_for_status = MagicMock()

    not_found_response = MagicMock(spec=httpx.Response)
    not_found_response.status_code = 404

    mock_client.get.side_effect = [ok_response, not_found_response]

    service = UangGueAPIService(
        base_url="http://uang-gue-api:8000",
        internal_secret="secret-123",
        client=mock_client,
    )

    ctx = await service.get_user_context(telegram_id=12345)
    assert isinstance(ctx, UserContext)
    assert ctx.user_id == 10

    missing = await service.get_user_context(telegram_id=99999)
    assert missing is None


@pytest.mark.asyncio
async def test_uanggue_api_create_transaction():
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    ok_response = MagicMock(spec=httpx.Response)
    ok_response.status_code = 201
    ok_response.json.return_value = {"id": 55, "status": "created"}
    ok_response.raise_for_status = MagicMock()
    mock_client.post.return_value = ok_response

    service = UangGueAPIService(
        base_url="http://uang-gue-api:8000",
        internal_secret="secret-123",
        client=mock_client,
    )
    payload = TransactionCreatePayload(
        telegram_id=12345,
        amount=25000,
        type="expense",
        description="Kopi",
        category_id=1,
        wallet_id=2,
        transaction_date=date(2026, 12, 18),
    )

    result = await service.create_transaction(payload)
    assert result["id"] == 55
    mock_client.post.assert_awaited_once()
