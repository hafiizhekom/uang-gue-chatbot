from datetime import date
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.schemas.transaction import (
    ExtractedTransaction,
    PendingTransaction,
    UserContext,
)


def _build_test_client(
    state_service=None,
    telegram_service=None,
    uanggue_api=None,
    gemini_service=None,
):
    settings = Settings(
        TELEGRAM_BOT_TOKEN="bot-token",
        TELEGRAM_WEBHOOK_SECRET="secret-token",
        GEMINI_API_KEY="gemini-key",
        UANGGUE_API_BASE_URL="http://uang-gue-api:8000",
        UANGGUE_INTERNAL_TOKEN="internal-secret",
        REDIS_URL="redis://localhost:6379/1",
    )
    app = create_app(
        settings=settings,
        state_service=state_service or AsyncMock(),
        telegram_service=telegram_service or AsyncMock(),
        uanggue_api=uanggue_api or AsyncMock(),
        gemini_service=gemini_service or MagicMock(),
    )
    return TestClient(app)


def test_health_endpoint():
    client = _build_test_client()
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_webhook_rejects_invalid_secret():
    client = _build_test_client()
    resp = client.post(
        "/webhook/telegram",
        headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"},
        json={"update_id": 1},
    )
    assert resp.status_code == 403


def test_webhook_unregistered_user():
    state = AsyncMock()
    state.get_user_context.return_value = None
    uanggue_api = AsyncMock()
    uanggue_api.get_user_context.return_value = None
    telegram = AsyncMock()

    client = _build_test_client(
        state_service=state,
        uanggue_api=uanggue_api,
        telegram_service=telegram,
    )

    resp = client.post(
        "/webhook/telegram",
        headers={"X-Telegram-Bot-Api-Secret-Token": "secret-token"},
        json={
            "update_id": 10,
            "message": {
                "message_id": 1,
                "from": {"id": 12345, "first_name": "Budi"},
                "chat": {"id": 12345, "type": "private"},
                "text": "beli kopi 25rb",
            },
        },
    )
    assert resp.status_code == 200
    telegram.send_message.assert_awaited_once()
    assert "belum terhubung" in telegram.send_message.call_args.kwargs["text"].lower()


def test_webhook_complete_transaction_sends_confirmation():
    ctx = UserContext(
        user_id=10,
        categories=[{"id": 1, "name": "Makanan"}],
        wallets=[{"id": 2, "name": "GoPay"}],
    )
    state = AsyncMock()
    state.get_user_context.return_value = ctx
    telegram = AsyncMock()
    gemini = MagicMock()
    gemini.extract_transaction.return_value = ExtractedTransaction(
        amount=25000,
        type="expense",
        description="Kopi",
        category_id=1,
        wallet_id=2,
        transaction_date=date(2026, 12, 18),
    )

    client = _build_test_client(
        state_service=state,
        telegram_service=telegram,
        gemini_service=gemini,
    )

    resp = client.post(
        "/webhook/telegram",
        headers={"X-Telegram-Bot-Api-Secret-Token": "secret-token"},
        json={
            "update_id": 11,
            "message": {
                "message_id": 2,
                "from": {"id": 12345, "first_name": "Budi"},
                "chat": {"id": 12345, "type": "private"},
                "text": "beli kopi 25rb pakai gopay",
            },
        },
    )
    assert resp.status_code == 200
    state.save_pending_tx.assert_awaited_once()
    telegram.send_message.assert_awaited_once()
    assert "inline_keyboard" in telegram.send_message.call_args.kwargs["reply_markup"]


def test_webhook_incomplete_transaction_asks_clarification():
    ctx = UserContext(
        user_id=10,
        categories=[{"id": 1, "name": "Makanan"}],
        wallets=[{"id": 2, "name": "GoPay"}],
    )
    state = AsyncMock()
    state.get_user_context.return_value = ctx
    telegram = AsyncMock()
    gemini = MagicMock()
    gemini.extract_transaction.return_value = ExtractedTransaction(
        amount=None,
        type="expense",
        description="Kopi",
        category_id=1,
        wallet_id=None,
        transaction_date=date(2026, 12, 18),
    )

    client = _build_test_client(
        state_service=state,
        telegram_service=telegram,
        gemini_service=gemini,
    )

    resp = client.post(
        "/webhook/telegram",
        headers={"X-Telegram-Bot-Api-Secret-Token": "secret-token"},
        json={
            "update_id": 12,
            "message": {
                "message_id": 3,
                "from": {"id": 12345, "first_name": "Budi"},
                "chat": {"id": 12345, "type": "private"},
                "text": "beli kopi",
            },
        },
    )
    assert resp.status_code == 200
    state.save_pending_tx.assert_not_awaited()
    telegram.send_message.assert_awaited_once()


def test_webhook_callback_confirm_and_cancel():
    pending = PendingTransaction(
        tx_id="tx-1",
        chat_id=12345,
        transaction=ExtractedTransaction(
            amount=25000,
            type="expense",
            description="Kopi",
            category_id=1,
            wallet_id=2,
            transaction_date=date(2026, 12, 18),
        ),
    )
    state = AsyncMock()
    state.get_pending_tx.return_value = pending
    uanggue_api = AsyncMock()
    telegram = AsyncMock()

    client = _build_test_client(
        state_service=state,
        uanggue_api=uanggue_api,
        telegram_service=telegram,
    )

    # Confirm
    resp_confirm = client.post(
        "/webhook/telegram",
        headers={"X-Telegram-Bot-Api-Secret-Token": "secret-token"},
        json={
            "update_id": 13,
            "callback_query": {
                "id": "cb-1",
                "from": {"id": 12345, "first_name": "Budi"},
                "message": {
                    "message_id": 4,
                    "chat": {"id": 12345, "type": "private"},
                },
                "data": "confirm:tx-1",
            },
        },
    )
    assert resp_confirm.status_code == 200
    uanggue_api.create_transaction.assert_awaited_once()
    state.delete_pending_tx.assert_awaited_with("tx-1")
    telegram.answer_callback_query.assert_awaited_once()

    # Cancel
    state.delete_pending_tx.reset_mock()
    resp_cancel = client.post(
        "/webhook/telegram",
        headers={"X-Telegram-Bot-Api-Secret-Token": "secret-token"},
        json={
            "update_id": 14,
            "callback_query": {
                "id": "cb-2",
                "from": {"id": 12345, "first_name": "Budi"},
                "message": {
                    "message_id": 5,
                    "chat": {"id": 12345, "type": "private"},
                },
                "data": "cancel:tx-1",
            },
        },
    )
    assert resp_cancel.status_code == 200
    state.delete_pending_tx.assert_awaited_with("tx-1")
