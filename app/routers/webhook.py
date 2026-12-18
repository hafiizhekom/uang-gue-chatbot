import uuid
from datetime import date

from fastapi import APIRouter, Header, HTTPException, Request, status

from app.schemas.telegram import TelegramUpdate
from app.schemas.transaction import PendingTransaction, TransactionCreatePayload

router = APIRouter()


@router.post("/webhook/telegram")
async def telegram_webhook(
    update: TelegramUpdate,
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict[str, bool]:
    settings = request.app.state.settings
    if x_telegram_bot_api_secret_token != settings.TELEGRAM_WEBHOOK_SECRET:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid webhook secret token",
        )

    state = request.app.state.state_service
    telegram = request.app.state.telegram_service
    uanggue_api = request.app.state.uanggue_api
    gemini = request.app.state.gemini_service

    if update.callback_query is not None:
        cb = update.callback_query
        data = cb.data or ""
        chat_id = cb.message.chat.id if cb.message else cb.from_user.id

        if data.startswith("confirm:"):
            tx_id = data.split(":", 1)[1]
            pending = await state.get_pending_tx(tx_id)
            if pending is None:
                await telegram.answer_callback_query(cb.id, text="Transaksi kedaluwarsa.")
                return {"ok": True}

            tx = pending.transaction
            payload = TransactionCreatePayload(
                telegram_id=cb.from_user.id,
                amount=tx.amount or 0,
                type=tx.type or "expense",
                description=tx.description or "",
                category_id=tx.category_id or 0,
                wallet_id=tx.wallet_id or 0,
                transaction_date=tx.transaction_date or date.today(),
            )
            await uanggue_api.create_transaction(payload)
            await state.delete_pending_tx(tx_id)
            await telegram.answer_callback_query(cb.id, text="Transaksi disimpan!")
            await telegram.send_message(
                chat_id=chat_id,
                text="✅ Transaksi berhasil dicatat ke UangGue!",
            )
            return {"ok": True}

        if data.startswith("cancel:"):
            tx_id = data.split(":", 1)[1]
            await state.delete_pending_tx(tx_id)
            await telegram.answer_callback_query(cb.id, text="Dibatalkan.")
            await telegram.send_message(
                chat_id=chat_id,
                text="❌ Pencatatan transaksi dibatalkan.",
            )
            return {"ok": True}

        await telegram.answer_callback_query(cb.id)
        return {"ok": True}

    if update.message is not None and update.message.text:
        msg = update.message
        if msg.from_user is None:
            return {"ok": True}

        telegram_id = msg.from_user.id
        chat_id = msg.chat.id

        ctx = await state.get_user_context(telegram_id)
        if ctx is None:
            ctx = await uanggue_api.get_user_context(telegram_id)
            if ctx is None:
                await telegram.send_message(
                    chat_id=chat_id,
                    text=(
                        "Akun Telegram kamu belum terhubung ke UangGue. "
                        "Silakan hubungkan akun melalui menu Pengaturan di aplikasi UangGue."
                    ),
                )
                return {"ok": True}
            await state.set_user_context(telegram_id, ctx)

        extracted = gemini.extract_transaction(
            text=msg.text,
            context=ctx,
            today_iso=date.today().isoformat(),
        )

        if not extracted.is_complete():
            await telegram.send_message(
                chat_id=chat_id,
                text=(
                    "Informasi transaksi belum lengkap (nominal, deskripsi, kategori, atau dompet). "
                    "Bisa sebutkan lagi dengan lebih jelas?"
                ),
            )
            return {"ok": True}

        tx_id = uuid.uuid4().hex[:12]
        pending = PendingTransaction(
            tx_id=tx_id,
            chat_id=chat_id,
            transaction=extracted,
        )
        await state.save_pending_tx(pending)

        summary = (
            f"Konfirmasi Transaksi:\n"
            f"- Tipe: {extracted.type}\n"
            f"- Nominal: {extracted.amount}\n"
            f"- Deskripsi: {extracted.description}\n"
            f"- Tanggal: {extracted.transaction_date}"
        )
        keyboard = {
            "inline_keyboard": [
                [
                    {"text": "✅ Simpan", "callback_data": f"confirm:{tx_id}"},
                    {"text": "❌ Batal", "callback_data": f"cancel:{tx_id}"},
                ]
            ]
        }
        await telegram.send_message(
            chat_id=chat_id,
            text=summary,
            reply_markup=keyboard,
        )

    return {"ok": True}
