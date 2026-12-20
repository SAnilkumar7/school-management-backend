import hashlib
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_async_db
from core.deps import require_student
from models.user import User
from models.academic import ClassRoom, StudentProfile, ExamTerm
from models.result import ResultBatch, StudentResult
from schemas.student import StudentProfileCreate, StudentProfileUpdate
from services.roll_service import RollNumberService
from services.pdf_service import PdfReportCardService
from services.serializers import serialize_student, serialize_result, serialize_batch

router = APIRouter()


def _overall_grade(pct: float) -> str:
    if pct >= 90:
        return "A+"
    if pct >= 80:
        return "A"
    if pct >= 70:
        return "B"
    if pct >= 60:
        return "C"
    if pct >= 50:
        return "D"
    return "E"


@router.get("/profile/me")
async def get_my_profile(
    current_user: Annotated[User, Depends(require_student)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    profile = res.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    return serialize_student(profile)


@router.post("/profile", status_code=status.HTTP_201_CREATED)
async def create_or_complete_profile(
    payload: StudentProfileCreate,
    current_user: Annotated[User, Depends(require_student)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    cls_res = await db.execute(select(ClassRoom).where(ClassRoom.id == payload.class_id))
    cls_obj = cls_res.scalar_one_or_none()
    if not cls_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected class not found.")

    res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    existing = res.scalar_one_or_none()

    if existing:
        existing.full_name = payload.full_name
        existing.class_id = payload.class_id
        existing.class_name = cls_obj.name
        existing.section = payload.section
        existing.date_of_birth = payload.date_of_birth
        existing.gender = payload.gender
        existing.guardian_name = payload.guardian_name
        existing.guardian_phone = payload.guardian_phone
        existing.address = payload.address
        if payload.photo_url is not None:
            existing.photo_url = payload.photo_url
        existing.is_profile_completed = True
        if not existing.roll_number:
            existing.roll_number = await RollNumberService.assign_roll_number_on_creation(
                db=db,
                class_id=payload.class_id,
                section=payload.section,
                academic_year=existing.academic_year,
                student_name=payload.full_name,
                exclude_student_id=existing.id,
            )
        await db.commit()
        await db.refresh(existing)
        return serialize_student(existing)

    roll_number = await RollNumberService.assign_roll_number_on_creation(
        db=db,
        class_id=payload.class_id,
        section=payload.section,
        academic_year=payload.academic_year or "2025-2026",
        student_name=payload.full_name,
    )

    profile = StudentProfile(
        user_id=current_user.id,
        email=current_user.email,
        full_name=payload.full_name,
        academic_year=payload.academic_year or "2025-2026",
        class_id=payload.class_id,
        class_name=cls_obj.name,
        section=payload.section,
        roll_number=roll_number,
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        guardian_name=payload.guardian_name,
        guardian_phone=payload.guardian_phone,
        address=payload.address,
        photo_url=payload.photo_url,
        is_profile_completed=True,
        status="ACTIVE",
        approval_status="APPROVED",
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return serialize_student(profile)


@router.patch("/profile/me")
async def update_my_profile(
    payload: StudentProfileUpdate,
    current_user: Annotated[User, Depends(require_student)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    profile = res.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")

    if payload.guardian_phone is not None:
        profile.guardian_phone = payload.guardian_phone
    if payload.address is not None:
        profile.address = payload.address
    if payload.photo_url is not None:
        profile.photo_url = payload.photo_url

    await db.commit()
    await db.refresh(profile)
    return serialize_student(profile)


@router.get("/results/me")
async def get_my_published_results(
    current_user: Annotated[User, Depends(require_student)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    exam_id: str | None = None,
):
    st_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    student = st_res.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")

    if exam_id:
        batch_res = await db.execute(
            select(ResultBatch).where(
                ResultBatch.class_id == student.class_id,
                ResultBatch.section == student.section,
                ResultBatch.exam_id == exam_id,
            )
        )
        batch = batch_res.scalar_one_or_none()

        if not batch or batch.status != "PUBLISHED":
            return {
                "published": False,
                "batch": serialize_batch(batch) if batch else None,
                "batches": [serialize_batch(batch)] if batch else [],
                "results": [],
            }

        res_res = await db.execute(
            select(StudentResult).where(
                StudentResult.student_id == student.id,
                StudentResult.exam_id == exam_id,
            )
        )
        rows = res_res.scalars().all()
        return {
            "published": True,
            "batch": serialize_batch(batch),
            "batches": [serialize_batch(batch)],
            "results": [serialize_result(r) for r in rows],
        }

    batches_res = await db.execute(
        select(ResultBatch).where(
            ResultBatch.class_id == student.class_id,
            ResultBatch.section == student.section,
        )
    )
    all_batches = batches_res.scalars().all()
    published_exam_ids = {b.exam_id for b in all_batches if b.status == "PUBLISHED"}

    rows = []
    if published_exam_ids:
        res_res = await db.execute(
            select(StudentResult).where(
                StudentResult.student_id == student.id,
                StudentResult.exam_id.in_(list(published_exam_ids)),
            )
        )
        rows = res_res.scalars().all()

    return {
        "published": len(published_exam_ids) > 0,
        "batches": [serialize_batch(b) for b in all_batches],
        "results": [serialize_result(r) for r in rows],
    }


@router.get("/results/download-pdf")
async def download_my_result_pdf(
    current_user: Annotated[User, Depends(require_student)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    exam_id: str = "exam_term1",
):
    st_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    student = st_res.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")

    batch_res = await db.execute(
        select(ResultBatch).where(
            ResultBatch.class_id == student.class_id,
            ResultBatch.section == student.section,
            ResultBatch.exam_id == exam_id,
            ResultBatch.status == "PUBLISHED",
        )
    )
    batch = batch_res.scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Official marksheet is not published yet.")

    res_res = await db.execute(
        select(StudentResult).where(
            StudentResult.student_id == student.id,
            StudentResult.exam_id == exam_id,
        )
    )
    entries = res_res.scalars().all()
    if not entries:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No examination entries recorded.")

    exam_res = await db.execute(select(ExamTerm).where(ExamTerm.id == exam_id))
    exam_obj = exam_res.scalar_one_or_none()

    results_data = [
        {
            "subject_name": e.subject_name,
            "max_marks": e.max_marks,
            "marks_obtained": e.marks_obtained,
            "grade": e.grade,
            "is_pass": e.is_pass,
        }
        for e in entries
    ]
    total_obt = sum(float(e.marks_obtained) for e in entries)
    total_max = sum(int(e.max_marks) for e in entries) or 100
    pct = round((total_obt / total_max) * 100, 1)
    verif = hashlib.sha256(f"{student.id}:{batch.id}:{total_obt}".encode()).hexdigest()[:12].upper()

    pdf_bytes = PdfReportCardService.generate_report_card(
        student_name=student.full_name,
        roll_number=student.roll_number or 0,
        class_name=student.class_name,
        section=student.section,
        exam_name=exam_obj.name if exam_obj else batch.exam_name,
        academic_year=student.academic_year,
        results_data=results_data,
        total_obtained=total_obt,
        total_max=total_max,
        percentage=pct,
        overall_grade=_overall_grade(pct),
        verification_code=f"ACP-{verif}",
    )

    safe_name = student.full_name.replace(" ", "_")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="ReportCard_{safe_name}.pdf"'},
    )
