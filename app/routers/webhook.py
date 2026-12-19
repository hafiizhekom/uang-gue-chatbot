from fastapi import APIRouter, Header, HTTPException, Request, status

from app.schemas.telegram import TelegramUpdate
from app.schemas.transaction import ChatExtractedTransaction

router = APIRouter()

FIELD_LABELS = {
    "kind": "Jenis Transaksi",
    "title": "Judul / Keterangan",
    "amount": "Nominal",
    "transaction_date": "Tanggal",
    "master_outcome_category_id": "Kategori Pengeluaran",
    "master_outcome_type_id": "Tipe Pengeluaran",
    "master_income_type_id": "Tipe Pemasukan",
    "master_payment_id": "Metode Pembayaran",
    "outcome_id": "Parent Outcome",
}


def _build_missing_keyboard(field: str, options: list[dict]) -> dict | None:
    if not options:
        return None
    rows = []
    for opt in options[:12]:
        label = str(opt.get("name") or opt.get("title") or opt.get("id"))
        opt_id = opt.get("id")
        rows.append([{"text": label, "callback_data": f"fill:{field}:{opt_id}"}])
    return {"inline_keyboard": rows}


def _build_confirm_keyboard() -> dict:
    return {
        "inline_keyboard": [
            [
                {"text": "✅ Simpan", "callback_data": "confirm:draft"},
                {"text": "❌ Batal", "callback_data": "cancel:draft"},
            ]
        ]
    }


def _format_summary(tx: dict) -> str:
    kind = tx.get("kind") or "outcome_flat"
    title = tx.get("title") or "-"
    amount = tx.get("amount") or 0
    tx_date = tx.get("transaction_date") or "-"
    return (
        f"Konfirmasi transaksi:\n"
        f"• Jenis: {kind}\n"
        f"• Judul: {title}\n"
        f"• Nominal: Rp{amount:,.0f}\n"
        f"• Tanggal: {tx_date}"
    )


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

    if update.callback_query is not None:
        cb = update.callback_query
        data = cb.data or ""
        chat_id = cb.message.chat.id if cb.message else cb.from_user.id

        if data == "confirm:draft":
            draft = await state.get_chat_draft(chat_id)
            if draft is None:
                await telegram.answer_callback_query(cb.id, text="Transaksi kedaluwarsa.")
                return {"ok": True}

            await uanggue_api.create_telegram_transaction(cb.from_user.id, draft)
            await state.delete_chat_draft(chat_id)
            await telegram.answer_callback_query(cb.id, text="Transaksi disimpan!")
            await telegram.send_message(
                chat_id=chat_id,
                text="✅ Transaksi berhasil dicatat ke UangGue!",
            )
            return {"ok": True}

        if data == "cancel:draft":
            await state.delete_chat_draft(chat_id)
            await telegram.answer_callback_query(cb.id, text="Transaksi dibatalkan.")
            await telegram.send_message(
                chat_id=chat_id,
                text="❌ Pencatatan transaksi dibatalkan.",
            )
            return {"ok": True}

        if data.startswith("fill:"):
            parts = data.split(":", 2)
            if len(parts) == 3:
                _, field, raw_val = parts
                draft = await state.get_chat_draft(chat_id)
                if draft is None:
                    await telegram.answer_callback_query(cb.id, text="Sesi kedaluwarsa, silakan ketik ulang.")
                    return {"ok": True}

                draft[field] = int(raw_val) if raw_val.isdigit() else raw_val
                await state.set_chat_draft(chat_id, draft)
                await telegram.answer_callback_query(cb.id, text="Dipilih!")

                parsed = ChatExtractedTransaction.model_validate(draft)
                missing = parsed.missing_fields()
                if not missing:
                    await telegram.send_message(
                        chat_id=chat_id,
                        text=_format_summary(draft),
                        reply_markup=_build_confirm_keyboard(),
                    )
                else:
                    next_field = missing[0]
                    label = FIELD_LABELS.get(next_field, next_field)
                    await telegram.send_message(
                        chat_id=chat_id,
                        text=f"Silakan lengkapi **{label}** ya.",
                    )
            return {"ok": True}

        return {"ok": True}

    if update.message is not None and update.message.text:
        msg = update.message
        chat_id = msg.chat.id
        telegram_id = msg.from_user.id if msg.from_user else chat_id
        text = msg.text.strip()

        if text.startswith("/start"):
            parts = text.split(maxsplit=1)
            if len(parts) == 2:
                token = parts[1].strip()
                res = await uanggue_api.verify_telegram_link(token, telegram_id)
                if res is None:
                    await telegram.send_message(
                        chat_id=chat_id,
                        text="❌ Token tidak valid atau sudah kedaluwarsa. Silakan generate ulang dari web UangGue.",
                    )
                else:
                    name = res.get("user_name", "")
                    await telegram.send_message(
                        chat_id=chat_id,
                        text=f"✅ Akun Telegram berhasil terhubung dengan {name}! Sekarang kamu bisa langsung catat transaksi di sini.",
                    )
            else:
                await telegram.send_message(
                    chat_id=chat_id,
                    text="Halo! Hubungkan akun UangGue kamu lewat tombol 'Hubungkan Telegram' di web, lalu kirim pesan transaksi seperti: 'beli kopi 25rb pakai gopay'.",
                )
            return {"ok": True}

        draft = await state.get_chat_draft(chat_id)
        result = await uanggue_api.extract_telegram_transaction(telegram_id, text, draft)
        if result is None:
            await telegram.send_message(
                chat_id=chat_id,
                text="Akun Telegram kamu belum terhubung ke UangGue. Silakan klik 'Hubungkan Telegram' di aplikasi web terlebih dahulu.",
            )
            return {"ok": True}

        tx = result["transaction"]
        await state.set_chat_draft(chat_id, tx)

        if result.get("is_complete"):
            await telegram.send_message(
                chat_id=chat_id,
                text=_format_summary(tx),
                reply_markup=_build_confirm_keyboard(),
            )
            return {"ok": True}

        missing = result.get("missing_fields", [])
        if missing:
            first_field = missing[0]
            label = FIELD_LABELS.get(first_field, first_field)
            raw_options = result.get("missing_options") or {}
            options = raw_options.get(first_field, []) if isinstance(raw_options, dict) else []
            keyboard = _build_missing_keyboard(first_field, options)
            await telegram.send_message(
                chat_id=chat_id,
                text=f"Boleh lengkapi **{label}**?",
                reply_markup=keyboard,
            )

    return {"ok": True}
