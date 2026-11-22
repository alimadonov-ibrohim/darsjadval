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

> Telegram Mini App faqat **HTTPS** manzilni qabul qiladi. Aiogram polling
> serverless'da ishlamagani uchun bot **VPS da doimiy jarayon** sifatida ishlaydi.
> Vercel'ga faqat statik frontendni qo'yish mumkin, lekin bu loyihada hamma
> narsa bitta VPS da joylashtiriladi.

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
ADMIN_IDS=<sizning Telegram ID>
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
- [ ] eMaktab integratsiyasi o'chirilgan (hozircha), soxta bahalar yo'q

## 5. Kuzatish

- API: `GET /health` → `{"status":"ok"}`
- Loglar: `darsjadval/logs/app.log` (lokal) yoki `docker compose logs`
- Xatolar klientga faqat `error.code` + `error.message` sifatida qaytadi.
