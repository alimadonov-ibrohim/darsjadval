# DARSJADVAL — arxitektura (v1)

## 0. Qarorlar

| Masala | Qaror |
|---|---|
| Eski `PythonProject48` boti | Saqlanadi (legacy/reference), yangi loyiha `darsjadval/` ichida |
| Ma'lumotlar bazasi | PostgreSQL (production), SQLite faqat lokal test/dev uchun (`DATABASE_URL` bilan tanlanadi) |
| Bot va API | Bitta **shared kernel** (`backend/app`): modellar + servislar + repositoriyalar. Aiogram va FastAPI bir xil kod va bir xil bazani ishlatadi → jadval "bir manba"dan keladi |
| Mini App auth | Telegram `initData` HMAC tekshiruvi → qisqa muddatli HMAC session token (`Authorization: Bearer`) |
| eMaktab | Hozircha integratsiya yo'q: faqat `emaktab_connections` + `*_cache` jadvallari va "hisob ulanmagan" empty-state. Keyincha `integrations/emaktab` adapteri ulanadi. Hech qanday demo/soxta bahalar ko'rsatilmaydi |
| Dizayn | Matn tavsifi: 2 ustunli menyu + oxirgi tugma to'liq kenglikda; Mini App dark dashboard `#111827 / #1F2937 / #3B82F6` |
| Vaqt | Barcha dars vaqtlari Toshkent vaqtida (`TIMEZONE`), yaratilgan sanalar UTC |

## 1. Umumiy sxema

```
        Telegram client
        /      |       \
   /start   buttons   WebApp (initData)
      |        |            |
      v        v            v
  +----------------+   +-------------------+
  | Aiogram bot    |   | React Mini App    |
  | (bot/)         |   | (frontend/)       |
  +-------+--------+   +---------+---------+
          |                      |
          |  shared kernel       | HTTPS /api/v1
          v                      v
  +---------------------------------------+
  | FastAPI (backend/app)                 |
  |  api -> services -> repositories -> DB|
  |  core/security: initData, JWT, crypto |
  +-----------+----------------+-----------+
              |                |
       +------v------+   +-----v------+
       | PostgreSQL  |   | Redis      |
       +-------------+   +------------+
```

## 2. Papka tuzilishi

```
darsjadval/
  backend/
    app/
      main.py                 # FastAPI app, lifespan, /health
      core/{config,logging,security,errors,constants}.py
      db/{base,session,models}.py
      schemas/{common,auth,user,schedule,admin}.py
      repositories/{users,classes,schedules,announcements}.py
      services/{auth,users,classes,schedule,imports,exports,announcements,notifications,emaktab}.py
      api/{deps.py,v1/...}
    alembic.ini, requirements.txt
  bot/
    main.py, __main__.py
    core/config.py
    keyboards/{reply,inline,callbacks}.py
    states/{registration,admin}.py
    handlers/{start,menu,schedule,reminders,announcements,admin}.py
  integrations/emaktab/{provider,disabled}.py     # stub, keyinroq
  imports/                  # Excel namunasi/shablon
  exports/                  # yaratilgan eksport fayllari (gitignore)
  database/migrations/      # Alembic migratsiyalari
  frontend/                 # React + TS + Vite + Tailwind + SDK + Recharts
  tests/                    # pytest (SQLite in-memory)
  docs/
  docker-compose.yml, .env.example, README.md
```

## 3. Ma'lumotlar modeli (17+ jadval)

`users`, `students`, `classes`, `subjects`, `teachers`, `schedules`, `lessons`,
`bell_schedules`, `grades_cache`, `homework_cache`, `attendance_cache`,
`emaktab_connections`, `announcements`, `notifications`, `admins`,
`import_history`, `class_change_requests`, `settings`, `delivery_logs`.

- `classes`: `grade` (5..11) + `letter` (A|B|C) + `name` ("7-A") + `is_active`.
  Foydalanuvchiga **faqat `is_active=true`** sinflar ko'rsatiladi.
- `schedules`: haftalik takrorlanuvchi slot (class_id, day_of_week 1..6, period,
  subject_id, teacher_id, room, start_time, end_time). Unique `(class_id, day, period)`.
- `lessons`: konkret sana bilan bog'langan dars (eslatma/homework uchun).
- `notifications`: eslatma yuborish jurnali (unique `user_id+lesson_id+date+offset` → takror yuborilmaydi).

## 4. API shartnomasi (`/api/v1`)

| Method | Path | Tavsif |
|---|---|---|
| POST | `/auth/telegram` | `{init_data}` → `{access_token, user}`; ro'yxatdan o'tmagan bo'lsa `403 REGISTRATION_REQUIRED` |
| GET | `/me` | profil, sinf, eMaktab ulanish holati |
| GET | `/schedule/today` · `/tomorrow` · `/week` | sinf bo'yicha jadval |
| GET | `/grades` | `{connected:false, items:[], message}` (integratsiya yo'q) |
| GET | `/homework` | `{connected:false, items:[]}` |
| GET | `/attendance` | `{connected:false, items:[], stats:null}` |
| GET | `/announcements` | sinfga tegishli e'lonlar |
| POST | `/profile/class-change` | `{class_id}` → admin tasdiqiga yuborish |
| GET/POST/PATCH | `/admin/classes` | sinf yaratish / faollashtirish (admin only) |
| GET | `/admin/users` | foydalanuvchilar (admin only) |

Barcha shaxsiy endpointlar **faqat o'z `telegram_id`** bo'yicha ma'lumot qaytaradi.

## 5. Xavfsizlik

1. `initData`: `data_check_string` = sort qilingan `key=value` lar `\n` bilan;
   `HMAC_SHA256(HMAC_SHA256(bot_token, 'WebAppData'), data_check_string)`; `auth_date` 24 soatdan eski bo'lmasligi kerak.
2. Session token: HMAC-SHA256, `exp` 12 soat, `tg_id` va `iat`; serverda `SECRET_KEY`.
3. eMaktab tokenlari: `cryptography.Fernet` (kalit `SECRET_KEY` dan hosil qilinadi) — hozircha ishlatilmaydi, tayyor turadi.
4. Admin: `ADMIN_IDS` + `admins` jadvali ikki tomonlama tekshiruv.
5. SQL faqat SQLAlchemy parametrlari; Excel: kengaytma/hajm/sarlavha validatsiyasi, formula inject qilinmaydi.
6. Xatolar tuzilgan JSON + log fayl; stack trace klientga chiqarilmaydi.

## 6. Bosqichlar (har biri test bilan tugallanadi)

0. Arxitektura va shartnomalar ✅
1. Backend core: config, modellar, sessiya, security, FastAPI skeleton
2. Domain servislar: sinflar, ro'yxatdan o'tish, jadval, import/eksport, e'lonlar
3. FastAPI v1 endpointlari + API testlari
4. Aiogram bot: to'liq registration + menyu + admin panel
5. React Mini App + build
6. Docker, deploy hujjatlari, yakuniy E2E tekshiruv
