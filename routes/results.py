from datetime import datetime
from typing import Annotated
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from core.database import get_async_db
from core.deps import require_admin, require_staff
from models.user import User
from models.academic import ClassRoom, Subject, ExamTerm, StudentProfile
from models.result import ResultBatch, StudentResult
from models.audit import AuditLog
from schemas.results import SaveDraftBatchRequest, ManualStudentResultRequest, PublishBatchRequest
from services.excel_service import ExcelValidationService
from services.serializers import serialize_batch, serialize_result

router = APIRouter()


def _grade(marks: float) -> str:
    if marks >= 90:
        return "A+"
    if marks >= 80:
        return "A"
    if marks >= 70:
        return "B"
    if marks >= 60:
        return "C"
    if marks >= 50:
        return "D"
    if marks >= 40:
        return "E"
    return "F"


@router.get("/batches")
async def list_batches(
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    b_res = await db.execute(select(ResultBatch).order_by(ResultBatch.updated_at.desc()))
    r_res = await db.execute(select(StudentResult))
    return {
        "result_batches": [serialize_batch(b) for b in b_res.scalars().all()],
        "results": [serialize_result(r) for r in r_res.scalars().all()],
    }


@router.post("/upload/validate")
async def validate_excel_marks(
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    file: UploadFile = File(...),
    class_id: str = Form(...),
    section: str = Form("A"),
):
    if not file.filename or not (file.filename.lower().endswith(".xlsx") or file.filename.lower().endswith(".csv")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only .xlsx or .csv files are accepted.")

    st_res = await db.execute(
        select(StudentProfile).where(
            StudentProfile.class_id == class_id,
            StudentProfile.section == section,
            StudentProfile.status == "ACTIVE",
            StudentProfile.approval_status == "APPROVED",
        )
    )
    roster = st_res.scalars().all()
    valid_rolls = [s.roll_number for s in roster if s.roll_number is not None]

    sub_res = await db.execute(select(Subject))
    subjects = list(sub_res.scalars().all())

    file_bytes = await file.read()
    try:
        rows, report = ExcelValidationService.parse_and_validate(
            file_bytes=file_bytes,
            valid_roster_roll_numbers=valid_rolls,
            subjects=subjects,
            class_id=class_id,
            section=section,
        )
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unable to parse spreadsheet: {str(exc)}")

    return {
        "rows": rows,
        "report": report,
    }


@router.post("/batch/draft")
async def save_draft_batch(
    payload: SaveDraftBatchRequest,
    request: Request,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    cls_res = await db.execute(select(ClassRoom).where(ClassRoom.id == payload.class_id))
    cls_obj = cls_res.scalar_one_or_none()
    exm_res = await db.execute(select(ExamTerm).where(ExamTerm.id == payload.exam_id))
    exm_obj = exm_res.scalar_one_or_none()
    sub_res = await db.execute(select(Subject))
    subjects = list(sub_res.scalars().all())

    st_res = await db.execute(
        select(StudentProfile).where(
            StudentProfile.class_id == payload.class_id,
            StudentProfile.section == payload.section,
            StudentProfile.status == "ACTIVE",
            StudentProfile.approval_status == "APPROVED",
        )
    )
    students_by_roll = {s.roll_number: s for s in st_res.scalars().all() if s.roll_number}

    b_res = await db.execute(
        select(ResultBatch).where(
            ResultBatch.class_id == payload.class_id,
            ResultBatch.section == payload.section,
            ResultBatch.exam_id == payload.exam_id,
        )
    )
    existing_batch = b_res.scalar_one_or_none()

    if existing_batch:
        existing_batch.version += 1
        existing_batch.status = "DRAFT"
        batch = existing_batch
    else:
        batch = ResultBatch(
            id=f"batch_{payload.class_id}_{payload.section}_{payload.exam_id}",
            academic_year=exm_obj.academic_year if exm_obj else "2025-2026",
            class_id=payload.class_id,
            class_name=cls_obj.name if cls_obj else payload.class_id,
            section=payload.section,
            exam_id=payload.exam_id,
            exam_name=exm_obj.name if exm_obj else payload.exam_id,
            status="DRAFT",
            version=1,
        )
        db.add(batch)

    passed_count = 0
    matched_count = 0
    for row in payload.parsed_rows:
        if not row.roll_number or row.roll_number not in students_by_roll:
            continue
        student = students_by_roll[row.roll_number]
        matched_count += 1
        await db.execute(
            delete(StudentResult).where(
                StudentResult.student_id == student.id,
                StudentResult.exam_id == payload.exam_id,
            )
        )

        all_passed = True
        for sub in subjects:
            score = float(row.marks.get(sub.code) or 0.0)
            is_pass = score >= sub.pass_marks
            if not is_pass:
                all_passed = False
            db.add(
                StudentResult(
                    id=f"res_{student.id}_{sub.id}_{payload.exam_id}",
                    student_id=student.id,
                    student_name=student.full_name,
                    roll_number=student.roll_number or 0,
                    class_id=payload.class_id,
                    section=payload.section,
                    exam_id=payload.exam_id,
                    subject_id=sub.id,
                    subject_name=sub.name,
                    max_marks=sub.max_marks,
                    marks_obtained=score,
                    grade=_grade(score),
                    is_pass=is_pass,
                    remarks="Satisfactory" if is_pass else "Remediation needed",
                )
            )
        if all_passed:
            passed_count += 1

    batch.total_students = matched_count
    batch.passed_students = passed_count
    batch.updated_at = datetime.utcnow()

    db.add(
        AuditLog(
            admin_id=staff.id,
            admin_email=staff.email,
            action="SAVE_DRAFT_RESULTS",
            target_entity="ResultBatch",
            target_id=batch.id,
            changes_summary=f"Saved draft results v{batch.version} for {batch.class_name} Sec-{payload.section} ({matched_count} students).",
            ip_address=(request.client.host if request.client else "127.0.0.1"),
        )
    )
    await db.commit()
    await db.refresh(batch)

    r_res = await db.execute(select(StudentResult).where(StudentResult.class_id == payload.class_id, StudentResult.section == payload.section, StudentResult.exam_id == payload.exam_id))
    return {
        "batch": serialize_batch(batch),
        "results": [serialize_result(r) for r in r_res.scalars().all()],
    }


@router.post("/manual")
async def save_manual_student_marks(
    payload: ManualStudentResultRequest,
    request: Request,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    """Allows Admin or Teacher to directly enter/update subject marks for a specific student."""
    st_res = await db.execute(select(StudentProfile).where(StudentProfile.id == payload.student_id))
    student = st_res.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    sub_res = await db.execute(select(Subject))
    subjects = {s.code: s for s in sub_res.scalars().all()}
    subjects_by_id = {s.id: s for s in subjects.values()}

    await db.execute(
        delete(StudentResult).where(
            StudentResult.student_id == student.id,
            StudentResult.exam_id == payload.exam_id,
        )
    )

    for key, val in payload.marks.items():
        sub = subjects.get(key) or subjects_by_id.get(key)
        if not sub:
            continue
        score = float(val)
        if score < 0 or score > sub.max_marks:
            raise HTTPException(status_code=400, detail=f"Marks for {sub.name} must be 0..{sub.max_marks}.")
        is_pass = score >= sub.pass_marks
        db.add(
            StudentResult(
                id=f"res_{student.id}_{sub.id}_{payload.exam_id}",
                student_id=student.id,
                student_name=student.full_name,
                roll_number=student.roll_number or 0,
                class_id=student.class_id,
                section=student.section,
                exam_id=payload.exam_id,
                subject_id=sub.id,
                subject_name=sub.name,
                max_marks=sub.max_marks,
                marks_obtained=score,
                grade=_grade(score),
                is_pass=is_pass,
                remarks="Satisfactory achievement" if is_pass else "Needs academic remediation",
            )
        )

    # Ensure a batch record exists
    b_res = await db.execute(
        select(ResultBatch).where(
            ResultBatch.class_id == student.class_id,
            ResultBatch.section == student.section,
            ResultBatch.exam_id == payload.exam_id,
        )
    )
    batch = b_res.scalar_one_or_none()
    if not batch:
        exm_res = await db.execute(select(ExamTerm).where(ExamTerm.id == payload.exam_id))
        exm = exm_res.scalar_one_or_none()
        batch = ResultBatch(
            id=f"batch_{student.class_id}_{student.section}_{payload.exam_id}",
            academic_year=student.academic_year,
            class_id=student.class_id,
            class_name=student.class_name,
            section=student.section,
            exam_id=payload.exam_id,
            exam_name=exm.name if exm else payload.exam_id,
            status="DRAFT",
            version=1,
            total_students=1,
            passed_students=1,
        )
        db.add(batch)

    db.add(
        AuditLog(
            admin_id=staff.id,
            admin_email=staff.email,
            action="MANUAL_RESULTS_ENTRY",
            target_entity="StudentProfile",
            target_id=student.id,
            changes_summary=f"Entered/updated examination marks for {student.full_name} ({student.class_name}-{student.section}).",
            ip_address=(request.client.host if request.client else "127.0.0.1"),
        )
    )
    await db.commit()
    res_rows = await db.execute(select(StudentResult).where(StudentResult.student_id == student.id, StudentResult.exam_id == payload.exam_id))
    return {
        "batch": serialize_batch(batch),
        "results": [serialize_result(r) for r in res_rows.scalars().all()],
    }


@router.post("/batch/publish")
async def publish_batch(
    payload: PublishBatchRequest,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    if not payload.confirm_reviewed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Confirmation flag required.")
    res = await db.execute(select(ResultBatch).where(ResultBatch.id == payload.batch_id))
    batch = res.scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Result batch not found.")

    batch.status = "PUBLISHED"
    batch.published_at = datetime.utcnow()
    batch.published_by = admin.email

    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_email=admin.email,
            action="PUBLISH_RESULTS",
            target_entity="ResultBatch",
            target_id=batch.id,
            changes_summary=f"Published {batch.exam_name} for {batch.class_name}-{batch.section}.",
            ip_address=(request.client.host if request.client else "127.0.0.1"),
        )
    )
    await db.commit()
    await db.refresh(batch)
    return serialize_batch(batch)


@router.post("/batch/{batch_id}/unpublish")
async def unpublish_batch(
    batch_id: str,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(ResultBatch).where(ResultBatch.id == batch_id))
    batch = res.scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Result batch not found.")

    batch.status = "UNPUBLISHED"
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_email=admin.email,
            action="UNPUBLISH_RESULTS",
            target_entity="ResultBatch",
            target_id=batch.id,
            changes_summary=f"Withheld/unpublished results batch {batch.id} for review.",
            ip_address=(request.client.host if request.client else "127.0.0.1"),
        )
    )
    await db.commit()
    await db.refresh(batch)
    return serialize_batch(batch)
