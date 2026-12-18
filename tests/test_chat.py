from datetime import date
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.schemas.transaction import ChatExtractedTransaction


def _build_client(gemini_service=None):
    settings = Settings(
        TELEGRAM_BOT_TOKEN="bot-token",
        TELEGRAM_WEBHOOK_SECRET="secret-token",
        GEMINI_API_KEY="gemini-key",
        UANGGUE_API_BASE_URL="http://laravel.test",
        UANGGUE_INTERNAL_TOKEN="internal-secret",
        REDIS_URL="redis://redis:6379/1",
    )
    app = create_app(
        settings=settings,
        state_service=AsyncMock(),
        telegram_service=AsyncMock(),
        uanggue_api=AsyncMock(),
        gemini_service=gemini_service or MagicMock(),
    )
    return TestClient(app)


def test_chat_extract_rejects_invalid_secret():
    client = _build_client()
    resp = client.post(
        "/api/chat/extract",
        headers={"X-Internal-Secret": "wrong-secret"},
        json={
            "text": "beli kopi 25rb",
            "user_id": 10,
            "project_id": 1,
        },
    )
    assert resp.status_code == 403


def test_chat_extract_returns_complete_outcome_flat():
    gemini = MagicMock()
    gemini.extract_chat_transaction.return_value = ChatExtractedTransaction(
        kind="outcome_flat",
        title="Kopi Kenangan",
        amount=28000,
        transaction_date=date(2026, 12, 19),
        master_outcome_category_id=1,
        master_outcome_type_id=2,
        master_payment_id=3,
    )

    client = _build_client(gemini_service=gemini)
    resp = client.post(
        "/api/chat/extract",
        headers={"X-Internal-Secret": "internal-secret"},
        json={
            "text": "Kopi kenangan 28rb gopay",
            "user_id": 10,
            "project_id": 1,
            "outcome_categories": [{"id": 1, "name": "Makanan & Minuman"}],
            "outcome_types": [{"id": 2, "name": "Harian"}],
            "payments": [{"id": 3, "name": "GoPay"}],
        },
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["is_complete"] is True
    assert data["missing_fields"] == []
    assert data["transaction"]["kind"] == "outcome_flat"
    assert data["transaction"]["amount"] == 28000


def test_chat_extract_returns_missing_fields_when_incomplete():
    gemini = MagicMock()
    gemini.extract_chat_transaction.return_value = ChatExtractedTransaction(
        kind="income",
        title="Gaji bulanan",
        amount=10000000,
        transaction_date=date(2026, 12, 19),
        master_income_type_id=None,
        master_payment_id=4,
    )

    client = _build_client(gemini_service=gemini)
    resp = client.post(
        "/api/chat/extract",
        headers={"X-Internal-Secret": "internal-secret"},
        json={
            "text": "Gaji bulanan 10jt masuk BCA",
            "user_id": 10,
            "project_id": 1,
            "income_types": [{"id": 1, "name": "Gaji"}],
            "payments": [{"id": 4, "name": "BCA"}],
        },
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["is_complete"] is False
    assert data["missing_fields"] == ["master_income_type_id"]
