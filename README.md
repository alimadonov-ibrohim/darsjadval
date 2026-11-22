# 🎓 DARSJADVAL

O'zbekiston maktablari uchun professional **Telegram bot + Mini App + admin paneli**.
Dars jadvali, keyingi dars, eslatmalar, e'lonlar, sinflar va foydalanuvchilar
boshqaruvi — bitta backend manbasidan ishlaydi.

> Eski `PythonProject48` ildizidagi Aiogram+SQLite bot saqlab qolindi (legacy).
> Yangi loyiha shu `darsjadval/` papkasida.

## Texnologiyalar

| Qism | Stack |
|---|---|
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2, PostgreSQL (dev: SQLite), Redis, Alembic |
| Bot | Aiogram 3, FSM, inline/reply klaviaturalar |
| Mini App | React + TypeScript + Vite + Tailwind + Telegram Mini Apps SDK + Recharts |
| Excel | openpyxl (pandas shart emas) |
| Deploy | Docker Compose, HTTPS (nginx/Caddy) |

## Tez boshlash

```bash
cd darsjadval
pip install -r requirements.txt
copy .env.example .env     # BOT_TOKEN va ADMIN_IDS ni to'ldiring
uvicorn backend.app.main:app --port 8000
python -m bot
```

To'liq qo'llanma: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), arxitektura:
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Asosiy oqim

1. O'quvchi `/start` → ism → familiya → sinf raqami → harf → tasdiqlash → menyu.
   Ro'yxatdan o'tishda **faqat admin faollashtirgan sinflar** ko'rsatiladi.
2. Menyu 2 ustunli, oxirgi «ℹ️ Yordam» tugmasi to'liq kenglikda.
3. Admin `/admin` → 8 bo'lim: jadval, qo'ng'iroqlar, Excel, matn importi,
   eksport, sozlamalar, e'lon, foydalanuvchilar. Sinflar alohida boshqariladi.
4. Excel yuklash: fayl → tekshirish → preview (xatolar/dublikatlar bilan) →
   tasdiq → PostgreSQL. Eski slotlar faqat tegishli sinf/kunlarda almashtiriladi.
5. Mini App `/api/v1` orqali jadvalni oladi; `initData` backendda HMAC tekshiriladi.

## eMaktab haqida

Rasmiy eMaktab API hujjatlari tasdiqlanmaganligi sababli **integratsiya hozircha
o'chirilgan**. `grades_cache`, `homework_cache`, `attendance_cache` va
`emaktab_connections` jadvallari tayyor, lekin hech qanday soxta/demo bahalar
ko'rsatilmaydi. Mini App Baholar/Vazifalar/Davomat bo'limlari halol
"hisob ulanmagan" holatini ko'rsatadi. Rasmiy hujjatlar kelgach
`integrations/emaktab/provider.py` interfeysi asosida `OfficialProvider` qo'shiladi.

## Test

```bash
pytest -q
```

Barcha testlar real ma'lumotlarga tegmaydigan alohida SQLite bazada bajariladi.

## Xavfsizlik

- Telegram `initData` HMAC-SHA256 tekshiruvi + 24 soatlik `auth_date`
- HMAC session token (12 soat), shifrlangan eMaktab tokenlari uchun Fernet
- Admin API `ADMIN_IDS` + `admins` bilan himoyalangan
- Har bir o'quvchi faqat o'z sinfi/ma'lumotlarini ko'radi
- Excel: kengaytma/hajm tekshiruvi, formula injection'dan himoya
- Xatolar loglanadi, stack trace klientga chiqarilmaydi
