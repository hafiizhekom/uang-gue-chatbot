import json

from google import genai
from google.genai import types

from app.schemas.transaction import (
    ChatExtractedTransaction,
    ChatExtractRequest,
    ExtractedTransaction,
    UserContext,
)


class GeminiService:
    def __init__(
        self,
        client: genai.Client,
        model: str = "gemini-2.5-flash",
    ) -> None:
        self.client = client
        self.model = model

    def extract_transaction(
        self,
        text: str,
        context: UserContext,
        today_iso: str,
    ) -> ExtractedTransaction:
        prompt = (
            "Kamu adalah asisten pencatat keuangan pribadi.\n"
            f"Tanggal hari ini: {today_iso}.\n"
            f"Daftar kategori user (JSON): {json.dumps(context.categories, ensure_ascii=False)}\n"
            f"Daftar dompet/wallet user (JSON): {json.dumps(context.wallets, ensure_ascii=False)}\n\n"
            f"Ekstrak informasi transaksi dari pesan berikut: {text!r}\n"
            "Aturan:\n"
            "- Pilih category_id dan wallet_id yang paling cocok dari daftar di atas, atau null jika tidak jelas.\n"
            "- Jika tanggal tidak disebut, gunakan tanggal hari ini.\n"
            "- type harus 'income' atau 'expense'.\n"
            "- amount berupa angka positif. Konversi singkatan nominal Indonesia: 'rb'/'ribu'/'k' = x1000 (mis. '15rb' -> 15000), 'jt'/'juta' = x1000000 (mis. '2jt' -> 2000000). Set null hanya jika benar-benar tidak ada nominal.\n"
        )

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ExtractedTransaction,
                temperature=0.1,
            ),
        )

        return ExtractedTransaction.model_validate_json(response.text)

    def extract_chat_transaction(
        self,
        payload: ChatExtractRequest,
        today_iso: str,
    ) -> ChatExtractedTransaction:
        draft_section = ""
        if payload.draft is not None:
            draft_section = (
                f"Draft transaksi sebelumnya (JSON): {payload.draft.model_dump_json()}\n"
                "Gabungkan informasi baru dari pesan user ke draft di atas. "
                "Pertahankan field yang sudah terisi di draft kecuali user secara eksplisit mengoreksinya.\n\n"
            )

        prompt = (
            "Kamu adalah asisten pencatat keuangan pribadi UangGue (insert-only).\n"
            f"Tanggal hari ini: {today_iso}.\n"
            f"Master Outcome Categories (JSON): {json.dumps(payload.outcome_categories, ensure_ascii=False)}\n"
            f"Master Outcome Types (JSON): {json.dumps(payload.outcome_types, ensure_ascii=False)}\n"
            f"Master Income Types (JSON): {json.dumps(payload.income_types, ensure_ascii=False)}\n"
            f"Master Payments (JSON): {json.dumps(payload.payments, ensure_ascii=False)}\n"
            f"Master Detail Tags (JSON): {json.dumps(payload.detail_tags, ensure_ascii=False)}\n"
            f"Parent Outcomes ber-detail (JSON): {json.dumps(payload.parent_outcomes, ensure_ascii=False)}\n\n"
            f"{draft_section}"
            f"Ekstrak informasi transaksi dari pesan berikut: {payload.text!r}\n"
            "Aturan:\n"
            "- kind harus salah satu dari: 'outcome_flat' (Pengeluaran), 'outcome_parent' (Pengeluaran Ber-detail), 'outcome_detail' (Detail Transaksi), 'income' (Pemasukan), atau null jika pesan bukan transaksi (mis. sapaan 'halo'/'hai').\n"
            "- Jangan mengarang, menebak, atau mengasumsikan ID jika tidak disebut atau tidak jelas di pesan user; set null agar sistem menanyakan ke user.\n"
            "- Jika tanggal tidak disebut, gunakan tanggal hari ini.\n"
            "- amount berupa angka positif. Konversi singkatan nominal Indonesia: 'rb'/'ribu'/'k' = x1000 (mis. '15rb' -> 15000), 'jt'/'juta' = x1000000 (mis. '2jt' -> 2000000). Set null hanya jika benar-benar tidak ada nominal.\n"
        )

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ChatExtractedTransaction,
                temperature=0.1,
            ),
        )

        return ChatExtractedTransaction.model_validate_json(response.text)
