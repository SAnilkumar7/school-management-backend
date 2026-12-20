from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_async_db
from core.deps import require_staff
from models.user import User
from models.academic import ClassRoom, Subject, ExamTerm, StudentProfile
from models.result import StudentResult
from services.analytics_service import AnalyticsEngine

router = APIRouter()


@router.get("/class/{class_id}")
async def get_class_analytics(
    class_id: str,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    section: Optional[str] = None,
    exam_id: str = "exam_term1",
):
    cls_res = await db.execute(select(ClassRoom).where(ClassRoom.id == class_id))
    cls_obj = cls_res.scalar_one_or_none()
    if not cls_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found.")

    exm_res = await db.execute(select(ExamTerm).where(ExamTerm.id == exam_id))
    exm_obj = exm_res.scalar_one_or_none()

    st_stmt = select(StudentProfile).where(
        StudentProfile.class_id == class_id,
        StudentProfile.status == "ACTIVE",
        StudentProfile.approval_status == "APPROVED",
    )
    if section:
        st_stmt = st_stmt.where(StudentProfile.section == section)
    st_res = await db.execute(st_stmt)
    class_students = list(st_res.scalars().all())

    res_stmt = select(StudentResult).where(
        StudentResult.class_id == class_id,
        StudentResult.exam_id == exam_id,
    )
    if section:
        res_stmt = res_stmt.where(StudentResult.section == section)
    r_res = await db.execute(res_stmt)
    student_results = list(r_res.scalars().all())

    sub_res = await db.execute(select(Subject))
    subjects = list(sub_res.scalars().all())

    return AnalyticsEngine.build_full_class_analytics(
        class_id=class_id,
        class_name=cls_obj.name,
        exam_name=exm_obj.name if exm_obj else "Term 1 Mid-Term Examinations",
        class_students=class_students,
        student_results=student_results,
        subjects=subjects,
    )
