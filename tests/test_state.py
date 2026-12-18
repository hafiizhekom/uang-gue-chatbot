from datetime import date
from unittest.mock import AsyncMock

import pytest

from app.schemas.transaction import ExtractedTransaction, PendingTransaction, UserContext
from app.services.state import StateService


@pytest.mark.asyncio
async def test_get_and_set_user_context():
    mock_redis = AsyncMock()
    service = StateService(redis_client=mock_redis, ttl_seconds=600)

    ctx = UserContext(
        user_id=10,
        categories=[{"id": 1, "name": "Makanan"}],
        wallets=[{"id": 2, "name": "GoPay"}],
    )

    await service.set_user_context(telegram_id=12345, context=ctx)
    mock_redis.set.assert_awaited_once_with(
        "user_ctx:12345",
        ctx.model_dump_json(),
        ex=600,
    )

    mock_redis.get.return_value = ctx.model_dump_json()
    loaded = await service.get_user_context(telegram_id=12345)
    assert loaded == ctx

    mock_redis.get.return_value = None
    assert await service.get_user_context(telegram_id=99999) is None


@pytest.mark.asyncio
async def test_save_get_and_delete_pending_tx():
    mock_redis = AsyncMock()
    service = StateService(redis_client=mock_redis, ttl_seconds=300)

    pending = PendingTransaction(
        tx_id="tx-abc",
        chat_id=12345,
        transaction=ExtractedTransaction(
            amount=50000,
            type="expense",
            description="Makan siang",
            category_id=1,
            wallet_id=2,
            transaction_date=date(2026, 12, 18),
        ),
    )

    await service.save_pending_tx(pending=pending)
    mock_redis.set.assert_awaited_once_with(
        "pending_tx:tx-abc",
        pending.model_dump_json(),
        ex=300,
    )

    mock_redis.get.return_value = pending.model_dump_json()
    loaded = await service.get_pending_tx(tx_id="tx-abc")
    assert loaded == pending

    await service.delete_pending_tx(tx_id="tx-abc")
    mock_redis.delete.assert_awaited_once_with("pending_tx:tx-abc")
