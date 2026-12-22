from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _build_test_client(
    state_service=None,
    uanggue_api=None,
    telegram_service=None,
    gemini_service=None,
) -> TestClient:
    settings = Settings(
        TELEGRAM_BOT_TOKEN="bot-token",
        TELEGRAM_WEBHOOK_SECRET="secret-token",
        GEMINI_API_KEY="gemini-key",
        UANGGUE_API_URL="http://uanggue-api",
        UANGGUE_INTERNAL_TOKEN="internal-secret",
        REDIS_URL="redis://redis:6379/1",
    )
    app = create_app(
        settings=settings,
        state_service=state_service or AsyncMock(),
        uanggue_api=uanggue_api or AsyncMock(),
        telegram_service=telegram_service or AsyncMock(),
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
        headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
        json={"update_id": 1},
    )
    assert resp.status_code == 403


def test_webhook_start_link_token_success():
    uanggue_api = AsyncMock()
    uanggue_api.verify_telegram_link.return_value = {"ok": True, "user_name": "Budi"}
    telegram = AsyncMock()

    client = _build_test_client(uanggue_api=uanggue_api, telegram_service=telegram)
    resp = client.post(
        "/webhook/telegram",
        headers={"X-Telegram-Bot-Api-Secret-Token": "secret-token"},
        json={
            "update_id": 9,
            "message": {
                "message_id": 1,
                "from": {"id": 12345, "first_name": "Budi"},
                "chat": {"id": 12345, "type": "private"},
                "text": "/start abc123token",
            },
        },
    )
    assert resp.status_code == 200
    uanggue_api.verify_telegram_link.assert_awaited_once_with("abc123token", 12345)
    assert "Budi" in telegram.send_message.call_args.kwargs["text"]


def test_webhook_unregistered_user():
    state = AsyncMock()
    state.get_chat_draft.return_value = None
    uanggue_api = AsyncMock()
    uanggue_api.extract_telegram_transaction.return_value = None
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
    state = AsyncMock()
    state.get_chat_draft.return_value = None
    uanggue_api = AsyncMock()
    uanggue_api.extract_telegram_transaction.return_value = {
        "transaction": {
            "kind": "outcome_flat",
            "title": "Kopi",
            "amount": 25000,
            "transaction_date": "2026-12-19",
            "master_outcome_category_id": 1,
            "master_payment_id": 2,
            "master_period_id": 11,
        },
        "is_complete": True,
        "missing_fields": [],
        "missing_options": {},
    }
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
    state.set_chat_draft.assert_awaited_once()
    call_kwargs = telegram.send_message.call_args.kwargs
    assert "Rp25,000" in call_kwargs["text"]
    assert call_kwargs["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "confirm:draft"


def test_webhook_incomplete_transaction_sends_inline_options():
    state = AsyncMock()
    state.get_chat_draft.return_value = None
    uanggue_api = AsyncMock()
    uanggue_api.extract_telegram_transaction.return_value = {
        "transaction": {
            "kind": "outcome_flat",
            "title": "Kopi",
            "amount": 25000,
            "transaction_date": "2026-12-19",
            "master_outcome_category_id": 1,
            "master_payment_id": None,
            "master_period_id": 11,
        },
        "is_complete": False,
        "missing_fields": ["master_payment_id"],
        "missing_options": {
            "master_payment_id": [
                {"id": 2, "name": "BCA"},
                {"id": 6, "name": "Gopay"},
            ]
        },
    }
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
            "update_id": 12,
            "message": {
                "message_id": 3,
                "from": {"id": 12345, "first_name": "Budi"},
                "chat": {"id": 12345, "type": "private"},
                "text": "beli kopi 25rb",
            },
        },
    )

    assert resp.status_code == 200
    call_kwargs = telegram.send_message.call_args.kwargs
    assert "Metode Pembayaran" in call_kwargs["text"]
    assert call_kwargs["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "fill:master_payment_id:2"


def test_webhook_callback_confirm_and_cancel():
    state = AsyncMock()
    state.get_chat_draft.return_value = {
        "kind": "outcome_flat",
        "title": "Kopi",
        "amount": 25000,
        "transaction_date": "2026-12-19",
        "master_outcome_category_id": 1,
        "master_payment_id": 2,
        "master_period_id": 11,
    }
    uanggue_api = AsyncMock()
    telegram = AsyncMock()

    client = _build_test_client(
        state_service=state,
        uanggue_api=uanggue_api,
        telegram_service=telegram,
    )

    resp_confirm = client.post(
        "/webhook/telegram",
        headers={"X-Telegram-Bot-Api-Secret-Token": "secret-token"},
        json={
            "update_id": 13,
            "callback_query": {
                "id": "cb-1",
                "from": {"id": 12345, "first_name": "Budi"},
                "message": {"message_id": 4, "chat": {"id": 12345, "type": "private"}},
                "data": "confirm:draft",
            },
        },
    )
    assert resp_confirm.status_code == 200
    uanggue_api.create_telegram_transaction.assert_awaited_once()
    state.delete_chat_draft.assert_awaited_once_with(12345)

    resp_cancel = client.post(
        "/webhook/telegram",
        headers={"X-Telegram-Bot-Api-Secret-Token": "secret-token"},
        json={
            "update_id": 14,
            "callback_query": {
                "id": "cb-2",
                "from": {"id": 12345, "first_name": "Budi"},
                "message": {"message_id": 4, "chat": {"id": 12345, "type": "private"}},
                "data": "cancel:draft",
            },
        },
    )
    assert resp_cancel.status_code == 200
    assert state.delete_chat_draft.await_count == 2
