from datetime import date

from app.schemas.telegram import TelegramUpdate
from app.schemas.transaction import (
    ExtractedTransaction,
    PendingTransaction,
    TransactionCreatePayload,
    UserContext,
)


def test_parse_telegram_text_message_update():
    payload = {
        "update_id": 10001,
        "message": {
            "message_id": 42,
            "from": {"id": 123456789, "first_name": "Budi", "username": "budi"},
            "chat": {"id": 123456789, "type": "private"},
            "text": "beli kopi 25rb pakai gopay",
        },
    }

    update = TelegramUpdate.model_validate(payload)
    assert update.update_id == 10001
    assert update.message is not None
    assert update.message.text == "beli kopi 25rb pakai gopay"
    assert update.message.from_user is not None
    assert update.message.from_user.id == 123456789
    assert update.message.chat.id == 123456789
    assert update.callback_query is None


def test_parse_telegram_callback_query_update():
    payload = {
        "update_id": 10002,
        "callback_query": {
            "id": "cb-123",
            "from": {"id": 123456789, "first_name": "Budi"},
            "message": {
                "message_id": 43,
                "chat": {"id": 123456789, "type": "private"},
                "text": "Konfirmasi transaksi?",
            },
            "data": "confirm:tx-1",
        },
    }

    update = TelegramUpdate.model_validate(payload)
    assert update.update_id == 10002
    assert update.callback_query is not None
    assert update.callback_query.id == "cb-123"
    assert update.callback_query.from_user.id == 123456789
    assert update.callback_query.data == "confirm:tx-1"
    assert update.callback_query.message is not None
    assert update.callback_query.message.chat.id == 123456789


def test_extracted_transaction_is_complete():
    complete_tx = ExtractedTransaction(
        amount=25000,
        type="expense",
        description="Kopi",
        category_id=1,
        wallet_id=2,
        transaction_date=date(2026, 12, 18),
    )
    assert complete_tx.is_complete() is True

    incomplete_missing_amount = ExtractedTransaction(
        amount=None,
        type="expense",
        description="Kopi",
        category_id=1,
        wallet_id=2,
        transaction_date=date(2026, 12, 18),
    )
    assert incomplete_missing_amount.is_complete() is False

    incomplete_missing_wallet = ExtractedTransaction(
        amount=25000,
        type="expense",
        description="Kopi",
        category_id=1,
        wallet_id=None,
        transaction_date=date(2026, 12, 18),
    )
    assert incomplete_missing_wallet.is_complete() is False


def test_user_context_pending_and_create_payload():
    ctx = UserContext(
        user_id=10,
        categories=[{"id": 1, "name": "Makanan & Minuman"}],
        wallets=[{"id": 2, "name": "GoPay"}],
    )
    tx = ExtractedTransaction(
        amount=25000,
        type="expense",
        description="Kopi",
        category_id=1,
        wallet_id=2,
        transaction_date=date(2026, 12, 18),
    )
    pending = PendingTransaction(
        tx_id="tx-1",
        chat_id=123456789,
        transaction=tx,
    )
    payload = TransactionCreatePayload(
        telegram_id=123456789,
        amount=tx.amount,
        type=tx.type,
        description=tx.description,
        category_id=tx.category_id,
        wallet_id=tx.wallet_id,
        transaction_date=tx.transaction_date,
    )

    assert ctx.user_id == 10
    assert pending.tx_id == "tx-1"
    assert payload.amount == 25000
