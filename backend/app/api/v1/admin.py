"""Administrator API (ADMIN_IDS yoki admins jadvali orqali himoyalangan)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.deps import current_settings, current_user, require_admin
from ...core.config import Settings
from ...core.errors import NotFoundAppError, ValidationAppError
from ...db.models import School, User
from ...db.session import get_db
from ...repositories import classes as class_repo
from ...repositories import misc as misc_repo
from ...schemas.admin import (
    AnnouncementCreate,
    BlockRequest,
    ClassChangeReview,
    ClassCreateRequest,
    ClassToggleRequest,
    GradeImportRequest,
    HomeworkImportRequest,
    ImportCommitRequest,
    SettingRequest,
)
from sqlalchemy import select, delete
from ...schemas.quiz import QuizGenerateRequest
from ...schemas.common import OkResponse
from ...services import exports, imports
from ...services.announcements import AnnouncementService
from ...services.classes import ClassService
from ...services.emaktab import EmaktabService
from ...services.quiz import QuizService
from ...services.schedule import ScheduleService
from ...services.users import UserService

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/schools")
async def list_schools(db: AsyncSession = Depends(get_db)) -> list[dict]:
    rows = list((await db.scalars(select(School).order_by(School.id))).all())
    return [{"id": s.id, "name": s.name, "is_active": s.is_active} for s in rows]


@router.post("/schools", response_model=OkResponse)
async def create_school(
    body: dict | None = None,
    name: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> OkResponse:
    raw = name
    if body and isinstance(body, dict):
        raw = body.get("name") or raw
    raw = " ".join(str(raw or "").strip().split())
    if len(raw) < 3:
        raise ValidationAppError("Maktab nomi juda qisqa")
    exists = await db.scalar(select(School).where(School.name == raw))
    if exists:
        raise ValidationAppError("Bunday maktab allaqachon mavjud")
    db.add(School(name=raw, is_active=True))
    await db.flush()
    return OkResponse()


@router.delete("/schools/{school_id}", response_model=OkResponse)
async def delete_school(school_id: int, db: AsyncSession = Depends(get_db)) -> OkResponse:
    school = await db.get(School, school_id)
    if school is None:
        raise NotFoundAppError("Maktab topilmadi")
    # Basic: delete related classes/users? keep simple: just delete school if no classes
    classes_count = await db.scalar(select(class_repo.SchoolClass.id).where(class_repo.SchoolClass.school_id == school_id).limit(1))
    if classes_count is not None:
        raise ValidationAppError("Avval maktab sinflarini o'chiring yoki boshqa joyga ko'chiring")
    await db.delete(school)
    await db.flush()
    return OkResponse()


@router.get("/classes")
async def list_classes(db: AsyncSession = Depends(get_db), school_id: int | None = None) -> list[dict]:
    return await ClassService.all_view(db, school_id=school_id)


@router.post("/classes", response_model=OkResponse)
async def create_class(
    body: ClassCreateRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(current_settings),
    school_id: int | None = None,
) -> OkResponse:
    await ClassService.ensure_letters(db, body.grade, [letter.upper() for letter in body.letters], is_active=body.is_active, school_id=school_id)
    return OkResponse()


@router.patch("/classes/{class_id}", response_model=OkResponse)
async def update_class(class_id: int, body: ClassToggleRequest, db: AsyncSession = Depends(get_db)) -> OkResponse:
    if body.name:
        await ClassService.rename(db, class_id, body.name)
    if body.is_active is not None and await ClassService.toggle(db, class_id, body.is_active) is None:
        raise ValidationAppError("Sinf topilmadi")
    return OkResponse()


@router.delete("/classes/{class_id}", response_model=OkResponse)
async def delete_class(class_id: int, db: AsyncSession = Depends(get_db)) -> OkResponse:
    await ClassService.delete(db, class_id)
    return OkResponse()


@router.post("/grades", response_model=OkResponse)
async def import_grade(body: GradeImportRequest, db: AsyncSession = Depends(get_db)) -> OkResponse:
    await EmaktabService.import_grade(
        db,
        class_name=body.class_name,
        subject=body.subject,
        value=body.value,
        grade_date=body.grade_date,
        quarter=body.quarter,
        kind=body.kind,
    )
    return OkResponse()


@router.post("/homework", response_model=OkResponse)
async def import_homework(body: HomeworkImportRequest, db: AsyncSession = Depends(get_db)) -> OkResponse:
    await EmaktabService.import_homework(
        db,
        class_name=body.class_name,
        subject=body.subject,
        title=body.title,
        description=body.description,
        due_date=body.due_date,
    )
    return OkResponse()


@router.post("/quiz/generate")
async def generate_quiz(
    body: QuizGenerateRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(current_user),
) -> dict:
    school_class = await class_repo.get_by_name(db, body.class_name)
    if school_class is None:
        raise NotFoundAppError("Sinf topilmadi")
    created = await QuizService.queue_for_class(
        db,
        class_id=school_class.id,
        admin_id=admin.telegram_id if admin else None,
        subjects=body.subjects,
    )
    return {"queued": len(created), "subjects": [item.subject_name for item in created]}


@router.get("/quiz/status")
async def quiz_status(class_name: str, db: AsyncSession = Depends(get_db)) -> dict:
    school_class = await class_repo.get_by_name(db, class_name)
    if school_class is None:
        raise NotFoundAppError("Sinf topilmadi")
    items = await QuizService.ready_for_class(db, school_class.id)
    return {
        "ready": [
            {"id": item.id, "subject": item.subject_name, "questions": len(item.questions or [])}
            for item in items
        ]
    }


@router.get("/users")
async def list_users(
    class_name: str | None = None,
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    users = await UserService.list_for_admin(db, class_name=class_name, search=search)
    return [user.model_dump(mode="json") for user in users]


@router.post("/users/{telegram_id}/block", response_model=OkResponse)
async def block_user(telegram_id: int, body: BlockRequest, db: AsyncSession = Depends(get_db)) -> OkResponse:
    await UserService.set_blocked(db, telegram_id, body.blocked)
    return OkResponse()


@router.get("/change-requests")
async def change_requests(status: str = "pending", db: AsyncSession = Depends(get_db)) -> list[dict]:
    items = await misc_repo.list_class_change_requests(db, status=status)
    return [{"id": item.id, "user_id": item.user_id, "to_class_id": item.to_class_id, "status": item.status} for item in items]


@router.post("/change-requests/{request_id}/review", response_model=OkResponse)
async def review_request(
    request_id: int,
    body: ClassChangeReview,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> OkResponse:
    await UserService.review_class_change(db, request_id, body.approve, admin.telegram_id, body.note)
    return OkResponse()


@router.post("/import/preview")
async def preview_import(
    file: UploadFile = File(...),
    mode: str = Form("all"),
    target_class: str | None = Form(None),
    target_day: int | None = Form(None),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
    settings: Settings = Depends(current_settings),
) -> dict:
    data = await file.read()
    preview = imports.parse_excel(
        data,
        file.filename or "upload.xlsx",
        mode=mode,
        target_class=target_class,
        target_day=target_day,
        max_mb=settings.max_upload_mb,
    )
    history = await misc_repo.create_import_history(
        db,
        admin_id=admin.telegram_id,
        mode=mode,
        file_name=file.filename or "upload.xlsx",
        stats=preview.stats,
        payload={"rows": preview.rows, "classes": preview.classes},
    )
    return {"preview_id": history.id, **preview.as_dict()}


@router.post("/import/commit")
async def commit_import(
    body: ImportCommitRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    history = await misc_repo.get_import_history(db, body.preview_id)
    if history is None:
        raise ValidationAppError("Preview topilmadi")
    preview = imports.ImportPreview(
        mode=history.mode,
        rows=history.payload.get("rows", []),
        classes=history.payload.get("classes", []),
    )
    return await imports.commit_import(
        db, preview, admin_id=admin.telegram_id, file_name=history.file_name, history_id=history.id
    )


@router.get("/export")
async def export_schedule(
    class_name: str | None = None,
    day_of_week: int | None = None,
    db: AsyncSession = Depends(get_db),
) -> Response:
    bells_data = await ScheduleService.bells(db)
    bells = {period: (item.start_time.strftime("%H:%M"), item.end_time.strftime("%H:%M")) for period, item in bells_data.items()}
    if class_name and day_of_week:
        data = await exports.export_day(db, class_name, day_of_week, bells)
    elif class_name:
        data = await exports.export_class(db, class_name, bells)
    else:
        data = await exports.export_all(db, bells)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="darsjadval.xlsx"'},
    )


@router.get("/export/sample")
async def export_sample() -> Response:
    return Response(
        content=exports.sample_workbook(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="namuna.xlsx"'},
    )


@router.post("/announcements", response_model=OkResponse)
async def create_announcement(
    body: AnnouncementCreate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> OkResponse:
    await AnnouncementService.create(
        db,
        text=body.text,
        author_id=admin.telegram_id,
        author_name=admin.full_name,
        target_class_name=body.target_class_name,
    )
    return OkResponse()


@router.get("/settings/{key}")
async def get_setting(key: str, db: AsyncSession = Depends(get_db)) -> dict:
    return await misc_repo.get_setting(db, key)


@router.post("/settings", response_model=OkResponse)
async def set_setting(body: SettingRequest, db: AsyncSession = Depends(get_db)) -> OkResponse:
    await misc_repo.set_setting(db, body.key, body.value)
    return OkResponse()
