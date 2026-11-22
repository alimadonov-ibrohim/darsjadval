# API v1 shartnomasi

Base URL: `/api/v1`. Shaxsiy endpointlar: `Authorization: Bearer <access_token>`.

## Autentifikatsiya

```
POST /auth/telegram
{ "initData": "<Telegram WebApp.initData>" }
→ { "access_token": "...", "token_type": "bearer", "expires_in_hours": 12, "user": {...} }
```

`initData` backendda HMAC-SHA256 bilan tekshiriladi (`WebAppData` + BOT_TOKEN),
`auth_date` 24 soatdan eski bo'lmasligi kerak. Ro'yxatdan o'tmagan foydalanuvchi:
`403 REGISTRATION_REQUIRED`.

## Foydalanuvchi

| Method | Path | Natija |
|---|---|---|
| GET | `/me` | profil + `emaktab_connected` |
| POST | `/profile/class-change` | `{class_name:"8-A"}` → admin tasdiqiga so'rov |
| GET | `/schedule/today` | `{class_name,date,day_name,lessons[]}` |
| GET | `/schedule/tomorrow` | yuqoridagidek |
| GET | `/schedule/week` | `{class_name,days:[6 ta kun]}` |
| GET | `/schedule/next` | `{class_name,date,lesson,seconds_until}` |
| GET | `/schedule/bells` | qo'ng'iroq vaqtlari |
| GET | `/announcements` | sinfga tegishli e'lonlar |
| GET | `/grades` · `/homework` · `/attendance` | `{connected:false, items:[], message}` — rasmiy API yo'q |

`lesson`: `{period, subject, teacher, room, start_time:"HH:MM", end_time:"HH:MM", topic, homework}`.

## Admin

Barcha `/admin/*` endpointlari `ADMIN_IDS` yoki `admins` jadvali orqali himoyalangan.

| Method | Path | Vazifa |
|---|---|---|
| GET/POST | `/admin/classes` | sinflar ro'yxati / yaratish |
| PATCH | `/admin/classes/{id}` | faollashtirish/o'chirish |
| GET | `/admin/users?class_name=&search=` | foydalanuvchilar |
| POST | `/admin/users/{tg_id}/block` | bloklash |
| GET | `/admin/change-requests` | sinf o'zgartirish so'rovlari |
| POST | `/admin/change-requests/{id}/review` | tasdiqlash/rad etish |
| POST | `/admin/import/preview` | multipart `.xlsx` → `{preview_id, rows, errors, warnings, stats}` |
| POST | `/admin/import/commit` | `{preview_id}` → bazaga yozish |
| GET | `/admin/export?class_name=&day_of_week=` | `.xlsx` fayl |
| GET | `/admin/export/sample` | namuna `.xlsx` |
| POST | `/admin/announcements` | e'lon yaratish |
| GET/POST | `/admin/settings/{key}` · `/admin/settings` | sozlamalar |

## Xatolar

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "..." } }
```

Kodlar: `UNAUTHORIZED`, `INVALID_INIT_DATA`, `REGISTRATION_REQUIRED`, `FORBIDDEN`,
`NOT_FOUND`, `VALIDATION_ERROR`, `CONFLICT`, `EMAKTAB_NOT_CONFIGURED`, `INTERNAL_ERROR`.
