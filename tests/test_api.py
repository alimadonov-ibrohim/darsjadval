"""3-bosqich: FastAPI v1 endpointlari va ruxsatlar."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest
from httpx import ASGITransport, AsyncClient
from openpyxl import Workbook
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import current_settings
from backend.app.core.config import Settings, get_settings
from backend.app.main import app
from backend.app.services.users import UserService

BOT_TOKEN = "test-bot-token"
ADMIN_ID = 1
STUDENT_ID = 2001


def make_init_data(user_id: int, first_name: str = "Ali") -> str:
    data = {
        "auth_date": str(int(time.time())),
        "user": json.dumps({"id": user_id, "first_name": first_name, "username": "tester"}, separators=(",", ":")),
    }
    check = "\n".join(f"{key}={value}" for key, value in sorted(data.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    data["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(data)


@pytest.fixture
async def api(session) -> tuple[AsyncClient, Settings]:
    settings = Settings(
        bot_token=BOT_TOKEN,
        admin_ids=frozenset({ADMIN_ID}),
        secret_key="test-secret-key",
        timezone="Asia/Tashkent",
        session_ttl_hours=12,
    )
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[current_settings] = lambda: settings
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, settings
    app.dependency_overrides.clear()


async def register(session: AsyncSession, telegram_id: int, class_name: str = "7-A", first_name: str = "Ali") -> None:
    await UserService.register(
        session,
        telegram_id=telegram_id,
        first_name=first_name,
        last_name="Valiyev",
        class_name=class_name,
        admin_ids={ADMIN_ID},
    )
    await session.commit()


async def auth(client: AsyncClient, telegram_id: int) -> str:
    response = await client.post("/api/v1/auth/telegram", json={"initData": make_init_data(telegram_id)})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_auth_and_profile(api, session) -> None:
    client, _ = api
    response = await client.post("/api/v1/auth/telegram", json={"initData": make_init_data(STUDENT_ID)})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "REGISTRATION_REQUIRED"

    await register(session, STUDENT_ID)
    token = await auth(client, STUDENT_ID)
    me = await client.get("/api/v1/me", headers=auth_header(token))
    assert me.status_code == 200, me.text
    assert me.json()["telegram_id"] == STUDENT_ID
    assert me.json()["class_name"] == "7-A"
    assert me.json()["emaktab_connected"] is False


async def test_schedule_scoped_to_own_class(api, session) -> None:
    from backend.app.services.imports import commit_import, parse_text

    client, _ = api
    await register(session, STUDENT_ID, class_name="7-A")
    await register(session, 2002, class_name="7-B", first_name="Vali")
    preview = parse_text("Sinf: 7-A\nDushanba:\n1. Matematika — 08:00\n\nSinf: 7-B\nDushanba:\n1. Fizika — 08:00\n")
    await commit_import(session, preview, admin_id=ADMIN_ID)
    await session.commit()
    token = await auth(client, STUDENT_ID)
    headers = auth_header(token)

    week = await client.get("/api/v1/schedule/week", headers=headers)
    assert week.status_code == 200, week.text
    assert week.json()["class_name"] == "7-A"
    subjects = [item["subject"] for day in week.json()["days"] for item in day["lessons"]]
    assert "Matematika" in subjects
    assert "Fizika" not in subjects

    today = await client.get("/api/v1/schedule/today", headers=headers)
    assert today.status_code == 200
    assert today.json()["lessons"] == []  # yakshanba kuni dars yo'q

    other_token = await auth(client, 2002)
    other = await client.get("/api/v1/schedule/week", headers=auth_header(other_token))
    other_subjects = [item["subject"] for day in other.json()["days"] for item in day["lessons"]]
    assert other_subjects == ["Fizika"]


async def test_emaktab_empty_state(api, session) -> None:
    client, _ = api
    await register(session, STUDENT_ID)
    token = await auth(client, STUDENT_ID)
    for path in ("/api/v1/grades", "/api/v1/homework", "/api/v1/attendance"):
        response = await client.get(path, headers=auth_header(token))
        assert response.status_code == 200
        data = response.json()
        assert data["connected"] is False
        assert data["items"] == []
    response = await client.post("/api/v1/emaktab/connect", headers=auth_header(token))
    assert response.status_code == 501


async def test_admin_guard_and_management(api, session) -> None:
    client, _ = api
    await register(session, STUDENT_ID)
    await register(session, ADMIN_ID, first_name="Admin")
    user_token = await auth(client, STUDENT_ID)
    admin_token = await auth(client, ADMIN_ID)

    denied = await client.get("/api/v1/admin/classes", headers=auth_header(user_token))
    assert denied.status_code == 403
    allowed = await client.get("/api/v1/admin/classes", headers=auth_header(admin_token))
    assert allowed.status_code == 200
    assert len(allowed.json()) >= 21

    created = await client.post(
        "/api/v1/admin/classes",
        json={"grade": 6, "letters": ["A", "B"]},
        headers=auth_header(admin_token),
    )
    assert created.status_code == 200

    users = await client.get("/api/v1/admin/users?class_name=7-A", headers=auth_header(admin_token))
    assert users.status_code == 200
    assert all(item["class_name"] == "7-A" for item in users.json())

    blocked = await client.post(
        f"/api/v1/admin/users/{STUDENT_ID}/block",
        json={"blocked": True},
        headers=auth_header(admin_token),
    )
    assert blocked.status_code == 200
    denied_me = await client.get("/api/v1/me", headers=auth_header(user_token))
    assert denied_me.status_code == 403


def xlsx() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Sinf", "Kun", "Dars", "Fan", "Boshlanish", "Tugash", "O'qituvchi", "Xona"])
    sheet.append(["7-A", "Dushanba", 1, "Matematika", "08:00", "08:45", "Aliyev", "12"])
    import io

    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


async def test_admin_import_export_flow(api, session) -> None:
    client, _ = api
    await register(session, ADMIN_ID, first_name="Admin")
    token = await auth(client, ADMIN_ID)
    headers = auth_header(token)

    preview = await client.post(
        "/api/v1/admin/import/preview",
        files={"file": ("jadval.xlsx", xlsx(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"mode": "all"},
        headers=headers,
    )
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["stats"]["rows"] == 1
    assert body["preview_id"] > 0

    commit = await client.post(
        "/api/v1/admin/import/commit", json={"preview_id": body["preview_id"]}, headers=headers
    )
    assert commit.status_code == 200, commit.text
    assert commit.json()["added"] == 1

    exported = await client.get("/api/v1/admin/export?class_name=7-A", headers=headers)
    assert exported.status_code == 200
    assert "spreadsheetml" in exported.headers["content-type"]

    sample = await client.get("/api/v1/admin/export/sample", headers=headers)
    assert sample.status_code == 200


async def test_class_change_request(api, session) -> None:
    from backend.app.db.models import ClassChangeRequest

    client, _ = api
    await register(session, STUDENT_ID, class_name="7-A")
    await register(session, ADMIN_ID, first_name="Admin")
    token = await auth(client, STUDENT_ID)
    admin_token = await auth(client, ADMIN_ID)

    created = await client.post(
        "/api/v1/profile/class-change", json={"class_name": "8-A"}, headers=auth_header(token)
    )
    assert created.status_code == 200
    requests = await client.get("/api/v1/admin/change-requests", headers=auth_header(admin_token))
    assert len(requests.json()) == 1
    request_id = requests.json()[0]["id"]

    reviewed = await client.post(
        f"/api/v1/admin/change-requests/{request_id}/review",
        json={"approve": True, "note": "Tasdiqlandi"},
        headers=auth_header(admin_token),
    )
    assert reviewed.status_code == 200
    item = await session.get(ClassChangeRequest, request_id)
    assert item.status == "approved"
    me = await client.get("/api/v1/me", headers=auth_header(token))
    assert me.json()["class_name"] == "8-A"
