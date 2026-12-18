# uang-gue-bot

Microservice FastAPI ringan sebagai Telegram Gateway untuk ekosistem **UangGue** (Laravel API + React Vite). User dapat mencatat transaksi lewat chat natural language, mengonfirmasi via Inline Keyboard Telegram, lalu data dikirim ke `uang-gue` API.

## Environment Variables (`.env`)

Salin `.env.example` menjadi `.env` dan isi nilai berikut:

- `TELEGRAM_BOT_TOKEN`: Token bot dari `@BotFather`
- `TELEGRAM_WEBHOOK_SECRET`: Secret token acak untuk validasi header `X-Telegram-Bot-Api-Secret-Token`
- `GEMINI_API_KEY`: API Key Google Gemini
- `GEMINI_MODEL`: Default `gemini-2.5-flash`
- `UANGGUE_API_BASE_URL`: Base URL internal `uang-gue` Laravel API (mis. `http://uang-gue-api:8000`)
- `UANGGUE_INTERNAL_TOKEN`: Shared secret header `X-Internal-Secret` ke Laravel API
- `REDIS_URL`: URL Redis (sharing instance `uang-gue` di DB `/1`, mis. `redis://uang-gue-redis:6379/1`)

## Local Development

1. Pastikan stack `uang-gue` sudah berjalan sehingga external network `uang-gue_default` tersedia.
2. Jalankan service:
   ```bash
   docker compose up -d --build
   ```
3. Cek health endpoint:
   ```bash
   curl http://localhost:8001/health
   ```
4. Jalankan seluruh test suite di dalam Docker:
   ```bash
   docker run --rm -v "$(pwd):/app" -w /app uanggue-chatbot-bot python -m pytest -v
   ```

## Registrasi Webhook Telegram

Daftarkan URL HTTPS publik bot beserta `TELEGRAM_WEBHOOK_SECRET`:

```bash
curl -X POST "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://bot.domainkamu.com/webhook/telegram",
    "secret_token": "<TELEGRAM_WEBHOOK_SECRET>"
  }'
```

## Integrasi Ekosistem `uang-gue`

### Endpoint Laravel (`uang-gue`) yang dibutuhkan
- `GET /api/internal/telegram/context/{telegram_id}` (Header: `X-Internal-Secret`) -> mengembalikan `user_id`, `categories`, `wallets` (atau `404` jika belum terhubung).
- `POST /api/internal/telegram/transactions` (Header: `X-Internal-Secret`) -> menyimpan transaksi baru.

### Alur Account-Linking (`uang-gue-react`)
User menghubungkan akun Telegram mereka melalui halaman Pengaturan di `uang-gue-react` agar `telegram_id` tersimpan pada profil user di `uang-gue`.

## VPS Deployment

1. Pastikan container `uang-gue` dan Redis production berjalan di Docker network yang sama (`uang-gue_default`).
2. Siapkan `.env` production di server.
3. Build dan jalankan container:
   ```bash
   docker compose up -d --build
   ```
4. Arahkan reverse proxy (Nginx/Caddy/Traefik) dengan HTTPS ke port internal container (`8000`) untuk path `/webhook/telegram`.
5. Daftarkan webhook Telegram menggunakan URL HTTPS production tersebut.
