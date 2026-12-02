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
ADMIN_IDS=<Telegram ID lar, vergul bilan: 123456789,987654321>
MINI_APP_URL=http://localhost:5173/
DATABASE_URL=sqlite+aiosqlite:///./data/darsjadval.db
SECRET_KEY=<uzun tasodifiy satr>
GEMINI_API_KEY=<AI tekshiruv va AI testlar uchun kalit, ixtiyoriy>
```

`GEMINI_API_KEY` bo'lmasa AI bo'limlari jim o'chiriladi (asosiy funksiyalar
ishlayveradi). Kalit bor bo'lsa, `GEMINI_MODEL=gemini-3.5-flash-lite` va
zaxira modellar ishlatiladi; javob vaqti uchun `GEMINI_TIMEOUT_SECONDS=12`,
`GEMINI_TOTAL_SECONDS=18`, testlar uchun `QUIZ_BATCH_SECONDS=24` tavsiya etiladi.
Admin «🤖 AI tekshiruv» tugmasini bosganda avval umumiy tekshiruv chiqadi,
so'ngra suhbat rejimi ochiladi: admin yozgan matn jadval ma'lumotlari bilan
Gemini'ga yuboriladi. Suhbat tarixi FSM'da (serverless'da `USE_DB_FSM_STORAGE=true`
bo'lsa bazada) saqlanadi va oxirgi 5 javob bilan cheklanadi.

`/admin` va `/excel` buyruqlari faqat `ADMIN_IDS` dagi foydalanuvchilarning
Telegram menyusida ko'rinadi. Ro'yxat o'zgarganda `python -m scripts.sync_commands`
(orqali buyruqlarni qayta sinxronlash) yoki botni qayta ishga tushurish kifoya.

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

> Telegram Mini App faqat **HTTPS** manzilni qabul qiladi. Ikki variant bor:
> **VPS + Docker** (bot polling bilan doimiy jarayon sifatida ishlaydi, eslatmalar
> ham ishlaydi) yoki **Vercel** (bot webhook orqali, eslatmasiz — §6).

1. VPS ga Docker va Compose o'rnating (Ubuntu misoli):

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER   # keyin chiqib, qayta kiring
```

2. Reponi ko'chiring va `.env` yarating:

```bash
git clone https://github.com/alimadonov-ibrohim/darsjadval.git
cd darsjadval
cp .env.example .env
nano .env
```

3. `.env` da quyidagilarni **albatta** o'zgartiring:

```env
BOT_TOKEN=<BotFather bergan token>
ADMIN_IDS=<Telegram ID lar, vergul bilan: 123456789,987654321>
SECRET_KEY=<python -c "import secrets; print(secrets.token_urlsafe(48))" natijasi>
POSTGRES_PASSWORD=<kuchli parol>
DOMAIN=darsjadval.example.com
MINI_APP_URL=https://darsjadval.example.com/
CORS_ORIGINS=https://darsjadval.example.com
```

`DATABASE_URL` va `REDIS_URL` ni `.env` da yozish shart emas — Compose ularni
konteyner ichi uchun o'zi o'rnatadi (`postgres:5432`, `redis:6379`).

4. VPS firewall'da **80** va **443** portlarni oching. 8000/8080 faqat
   `127.0.0.1` ga bog'langan — tashqaridan ko'rinmaydi.

5. Hammasini ishga tushiring:

```bash
docker compose --profile https up -d --build
```

`migrate` xizmati birinchi bo'lib `alembic upgrade head` va `python -m backend.seed`
ni bajaradi; undan keyingina `api` va `bot` ishga tushadi. Caddy domen uchun
Let's Encrypt sertifikatini o'zi oladi va yangilaydi.

6. Tekshirish:

```bash
curl https://darsjadval.example.com/health
docker compose ps
docker compose logs -f api
docker compose logs -f bot
```

Kundalik xabar faqat VPS ishlab turganida yuboriladi. Botni qayta ishga
tushirish: `docker compose restart bot`.

### HTTPS'siz lokal sinov

```bash
docker compose up -d --build     # --profile https siz
# frontend: http://localhost:8080, API: http://localhost:8000/health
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
- [ ] `GEMINI_API_KEY` faqat `.env`/Vercel environment'da (git'da yo'q)
- [ ] eMaktab integratsiyasi o'chirilgan (hozircha), soxta bahalar yo'q

## 5. Kuzatish

- API: `GET /health` → `{"status":"ok"}`
- Loglar: `darsjadval/logs/app.log` (lokal) yoki `docker compose logs`
- Xatolar klientga faqat `error.code` + `error.message` sifatida qaytadi.

## 6. Vercel (serverless, webhook)

Polling o'rniga `api/index.py` ichidagi FastAPI ilovasi Telegram'dan kelgan
update'larni qabul qiladi (`POST /api/telegram/webhook`). Cheklovlar:

- doimiy fon vazifasi yo'q → **dars oldi eslatmalari ishlamaydi**
  (`ENABLE_NOTIFIER=false`), lekin **kundalik 06:00 jadval Vercel Cron bilan ishlaydi**;
- fayl tizimi read-only → loglar `/tmp` ga, Excel diagnostikasi o'tkazib
  yuboriladi;
- ma'lumotlar faqat **PostgreSQL** da saqlanadi (SQLite ishlamaydi).

### 6.1. Tayyorlash

```bash
# 1) Vercel environment variables
vercel env add BOT_TOKEN
vercel env add ADMIN_IDS
vercel env add DATABASE_URL
vercel env add SECRET_KEY
vercel env add WEBHOOK_SECRET
vercel env add USE_DB_FSM_STORAGE true
vercel env add ENABLE_NOTIFIER false
vercel env add AUTO_CREATE_SCHEMA true
vercel env add CRON_SECRET
vercel env add DAILY_DIGEST_ENABLED true
# AI tekshiruv va AI testlar uchun (kalit yo'q bo'lsa bo'limlar o'chiriladi):
vercel env add GEMINI_API_KEY
vercel env add GEMINI_MODEL gemini-3.5-flash-lite
vercel env add GEMINI_FALLBACK_MODELS gemini-flash-lite-latest,gemini-3.8-flash
vercel env add GEMINI_TIMEOUT_SECONDS 12
vercel env add GEMINI_TOTAL_SECONDS 18
vercel env add QUIZ_ENABLED true
vercel env add QUIZ_BATCH_SECONDS 24
vercel env add MINI_APP_URL https://<mini-app>.vercel.app/
vercel env add CORS_ORIGINS https://<mini-app>.vercel.app

# 2) Deploy
vercel --prod

# 3) Webhook'ni o'rnatish (deploy URL aniqlangandan keyin)
WEBHOOK_BASE_URL=https://<project>.vercel.app python -m scripts.setup_webhook
```

`WEBHOOK_SECRET` va `CRON_SECRET` uchun tasodifiy satr generatsiya qiling:
`python -c "import secrets; print(secrets.token_urlsafe(32))"`.

### 6.1.1. Kundalik 06:00 jadval

`vercel.json` dagi cron `0 1 * * *` (UTC) → Toshkent vaqti bilan 06:00 ga teng.
Hobby rejasida cron vaqti ±59 daqiqa siljishi mumkin; servis 60 daqiqlik
oyna ichida faqat bir marta yuboradi (`dedupe_key`). `CRON_SECRET` o'rnatilsa,
Vercel `Authorization: Bearer <CRON_SECRET>` sarlavhasini yuboradi.

Qo'lda sinov (faqat shu oynada yuboradi):
```bash
curl -H "Authorization: Bearer $CRON_SECRET" https://<project>.vercel.app/api/cron/digest
```

### 6.1.2. AI test navbati

Ikkinchi cron `0 2 * * *` (UTC, Hobby rejasi faqat kuniga bir marta cron
ruxsat beradi) — `/api/cron/quiz` ga murojaat qilib,
navbatdagi testlarni Gemini bilan tayyorlaydi. Bitta chaqiruvda
`QUIZ_BATCH_SECONDS=24` vaqt sarflanadi (Vercel `maxDuration=30`); qolganlari
keyingi chaqiruvda yoki admin «⚡ Navbatni tayyorlash» tugmasi bilan bajariladi.
Kundalik jadval yuborish va AI test generatsiyasi alohida funksiyalarga
ajratilgan, shuning uchun biri ikkinchisining vaqtini olmaydi.

```bash
curl -H "Authorization: Bearer $CRON_SECRET" https://<project>.vercel.app/api/cron/quiz
```

Agar Vercel rejangizda ikkita cron bo'lmasa, `/api/cron/quiz` ni qo'lda
chaqirish yoki admin tugmasidan foydalanish kifoya — testlar o'chib qolmaydi.

### 6.2. Mini App

Frontend alohida Vercel projectida qoladi. `VITE_API_URL` o'zgaruvchisini yangi
API manziliga o'zgartiring: `https://<project>.vercel.app/api/v1`. Mini App
to'g'ridan-to'g'ri API ga murojaat qiladi (CORS ruxsat etilgan); serverless
proxy funksiyasi kerak emas. Shundan keyin `MINI_APP_URL` va `CORS_ORIGINS` ni
shu frontend domeniga moslashtiring.

### 6.3. Tekshirish

```bash
curl https://<project>.vercel.app/health
```

Telegram'da botga `/start` yuboring. update kelganda Vercel function loglarida
xato yo'qligini tekshiring.
