from datetime import date
from unittest.mock import MagicMock

from app.schemas.transaction import ExtractedTransaction, UserContext
from app.services.gemini import GeminiService


def test_gemini_extract_transaction():
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = (
        '{"amount": 25000, "type": "expense", "description": "Kopi", '
        '"category_id": 1, "wallet_id": 2, "transaction_date": "2026-12-18"}'
    )
    mock_client.models.generate_content.return_value = mock_response

    service = GeminiService(client=mock_client, model="gemini-2.5-flash")
    context = UserContext(
        user_id=10,
        categories=[{"id": 1, "name": "Makanan & Minuman"}],
        wallets=[{"id": 2, "name": "GoPay"}],
    )

    result = service.extract_transaction(
        text="beli kopi 25rb pakai gopay",
        context=context,
        today_iso="2026-12-18",
    )

    assert isinstance(result, ExtractedTransaction)
    assert result.amount == 25000
    assert result.type == "expense"
    assert result.description == "Kopi"
    assert result.category_id == 1
    assert result.wallet_id == 2
    assert result.transaction_date == date(2026, 12, 18)
    assert result.is_complete() is True
    mock_client.models.generate_content.assert_called_once()
