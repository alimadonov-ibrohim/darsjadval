# Deploy qo'llanmasi

## 1. Lokal ishga tushirish (SQLite, tezkor)

```bash
cd darsjadval
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/macOS
pip install -r requirements.txt
copy .env.example .env          # yoki cp .env.example .env
```

`.env` da kamida:

```env
BOT_TOKEN=<BotFather token>
ADMIN_IDS=<sizning Telegram ID>
MINI_APP_URL=http://localhost:5173/
DATABASE_URL=sqlite+aiosqlite:///./data/darsjadval.db
SECRET_KEY=<uzun tasodifiy satr>
```

Ikki terminalda:

```bash
uvicorn backend.app.main:app --reload --port 8000
python -m bot
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

> Telegram Mini App faqat HTTPS manzilni qabul qiladi. Lokal sinov uchun
> `ngrok http 5173` yoki shunga o'xshash tunnel ishlating va `MINI_APP_URL` ni
> tunnel manziliga o'zgartiring.

## 2. Production (Docker + VPS + HTTPS)

1. VPS ga `docker` va `docker compose` o'rnating.
2. Loyihani ko'chiring, `.env` ni to'ldiring (`.env.example` asosida).
3. `SECRET_KEY` ni tasodifiy generator bilan yarating:
   `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
4. Postgres parolini `POSTGRES_PASSWORD` da belgilang.
5. Jadvallarni yarating (bir marta):

```bash
docker compose run --rm api alembic upgrade head
docker compose run --rm api python -m backend.seed
```

6. Xizmatlarni ishga tushiring:

```bash
docker compose up -d --build
```

7. HTTPS uchun nginx + Let's Encrypt (yoki Caddy) sozlang. `MINI_APP_URL`
   va `CORS_ORIGINS` faqat HTTPS domenni ko'rsatishi shart.

```bash
docker compose logs -f api
docker compose logs -f bot
```

## 3. Test

```bash
pytest -q
```

Barcha testlar izolyatsiya qilingan in-memory SQLite bazada ishlaydi, real
ma'lumotlarga tegmaydi.

## 4. Xavfsizlik nazorati

- [ ] `.env` git'da yo'q
- [ ] `SECRET_KEY` production'da o'zgartirilgan
- [ ] `ADMIN_IDS` to'g'ri
- [ ] HTTPS va domen `MINI_APP_URL`/`CORS_ORIGINS` da ko'rsatilgan
- [ ] Postgres paroli kuchli
- [ ] eMaktab integratsiyasi o'chirilgan (hozircha), soxta bahalar yo'q

## 5. Kuzatish

- API: `GET /health` → `{"status":"ok"}`
- Loglar: `darsjadval/logs/app.log` (lokal) yoki `docker compose logs`
- Xatolar klientga faqat `error.code` + `error.message` sifatida qaytadi.
