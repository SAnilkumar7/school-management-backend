from datetime import datetime
import secrets
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from core.database import get_async_db
from core.deps import require_admin, require_staff
from core.security import hash_password
from models.user import User, OtpCode
from models.academic import ClassRoom, StudentProfile, TeacherProfile
from models.result import ResultBatch, StudentResult
from models.lms import (
    StudentLessonProgress,
    AttendanceRecord,
    LeaveApplication,
    AssignmentSubmission,
    MentorMeetingLog,
    MentorMeetingRequest,
)
from models.audit import AuditLog
from schemas.student import AdminStudentCreate, AdminStudentUpdate, TeacherCreate, TeacherUpdate
from services.roll_service import RollNumberService
from services.serializers import (
    serialize_student,
    serialize_teacher,
    serialize_class,
    serialize_batch,
    serialize_result,
    serialize_audit,
)

router = APIRouter()


async def _log_audit(
    db: AsyncSession,
    admin: User,
    action: str,
    entity: str,
    target_id: str,
    summary: str,
    request: Request | None = None,
    old_values: dict | None = None,
    new_values: dict | None = None,
):
    db.add(
        AuditLog(
            admin_id=admin.id,
            admin_email=admin.email,
            action=action,
            target_entity=entity,
            target_id=target_id,
            changes_summary=summary,
            old_values=old_values,
            new_values=new_values,
            ip_address=(request.client.host if request and request.client else "127.0.0.1"),
        )
    )


async def _purge_student_records(db: AsyncSession, student_id: str, user_id: str | None):
    await db.execute(delete(StudentResult).where(StudentResult.student_id == student_id))
    await db.execute(delete(StudentLessonProgress).where(StudentLessonProgress.student_id == student_id))
    await db.execute(delete(AttendanceRecord).where(AttendanceRecord.student_id == student_id))
    await db.execute(delete(LeaveApplication).where(LeaveApplication.student_id == student_id))
    await db.execute(delete(AssignmentSubmission).where(AssignmentSubmission.student_id == student_id))
    await db.execute(delete(MentorMeetingLog).where(MentorMeetingLog.student_id == student_id))
    await db.execute(delete(MentorMeetingRequest).where(MentorMeetingRequest.student_id == student_id))
    await db.execute(delete(StudentProfile).where(StudentProfile.id == student_id))
    if user_id:
        await db.execute(delete(OtpCode).where(OtpCode.user_id == user_id))
        await db.execute(delete(User).where(User.id == user_id))


@router.get("/bootstrap")
async def get_admin_bootstrap(
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    """Returns students, teachers, result batches, results, and audit logs for Admin/Teacher console."""
    st_res = await db.execute(select(StudentProfile).order_by(StudentProfile.created_at.desc()))
    tch_res = await db.execute(select(TeacherProfile).order_by(TeacherProfile.created_at.desc()))
    batch_res = await db.execute(select(ResultBatch).order_by(ResultBatch.updated_at.desc()))
    res_res = await db.execute(select(StudentResult))

    audits = []
    if staff.role == "ADMIN":
        aud_res = await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(250))
        audits = [serialize_audit(a) for a in aud_res.scalars().all()]

    return {
        "students": [serialize_student(s) for s in st_res.scalars().all()],
        "teachers": [serialize_teacher(t) for t in tch_res.scalars().all()],
        "result_batches": [serialize_batch(b) for b in batch_res.scalars().all()],
        "results": [serialize_result(r) for r in res_res.scalars().all()],
        "audit_logs": audits,
    }


@router.get("/pending-approvals")
async def get_pending_approvals(
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    st_res = await db.execute(
        select(StudentProfile).where(StudentProfile.approval_status == "PENDING").order_by(StudentProfile.created_at.desc())
    )
    tch_res = await db.execute(
        select(TeacherProfile).where(TeacherProfile.approval_status == "PENDING").order_by(TeacherProfile.created_at.desc())
    )
    return {
        "pending_students": [serialize_student(s) for s in st_res.scalars().all()],
        "pending_teachers": [serialize_teacher(t) for t in tch_res.scalars().all()],
    }


@router.post("/students")
async def admin_create_student(
    payload: AdminStudentCreate,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    cls_res = await db.execute(select(ClassRoom).where(ClassRoom.id == payload.class_id))
    cls_obj = cls_res.scalar_one_or_none()
    if not cls_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected class not found.")

    email = (payload.email or f"{payload.full_name.lower().replace(' ', '.')}.{secrets.randbelow(999)}@academiapro.edu").lower().strip()
    existing_u = await db.execute(select(User).where(User.email == email))
    if existing_u.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A user with this email already exists.")

    user = User(
        email=email,
        password_hash=hash_password(secrets.token_urlsafe(18)),
        role="STUDENT",
        is_active=True,
        approval_status="APPROVED",
    )
    db.add(user)
    await db.flush()

    roll = await RollNumberService.assign_roll_number_on_creation(
        db=db,
        class_id=payload.class_id,
        section=payload.section,
        academic_year=payload.academic_year,
        student_name=payload.full_name,
    )

    profile = StudentProfile(
        user_id=user.id,
        email=email,
        full_name=payload.full_name,
        academic_year=payload.academic_year,
        class_id=payload.class_id,
        class_name=cls_obj.name,
        section=payload.section,
        roll_number=roll,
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
    await db.flush()

    await _log_audit(
        db,
        admin,
        "ADMIT_STUDENT",
        "StudentProfile",
        profile.id,
        f"Admitted student {profile.full_name} into {cls_obj.name}-{profile.section} (Roll #{roll}).",
        request,
    )
    await db.commit()
    await db.refresh(profile)
    return serialize_student(profile)


@router.post("/students/{student_id}/approve")
async def approve_student(
    student_id: str,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(StudentProfile).where(StudentProfile.id == student_id))
    student = res.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    user_res = await db.execute(select(User).where(User.id == student.user_id))
    user = user_res.scalar_one_or_none()

    roll = student.roll_number
    if not roll:
        roll = await RollNumberService.assign_roll_number_on_creation(
            db=db,
            class_id=student.class_id,
            section=student.section,
            academic_year=student.academic_year,
            student_name=student.full_name,
            exclude_student_id=student.id,
        )

    student.approval_status = "APPROVED"
    student.status = "ACTIVE"
    student.roll_number = roll
    if user:
        user.approval_status = "APPROVED"
        user.is_active = True

    await _log_audit(
        db,
        admin,
        "APPROVE_STUDENT",
        "StudentProfile",
        student.id,
        f"Approved registration for {student.full_name} ({student.class_name}-{student.section}, Roll #{roll}).",
        request,
    )
    await db.commit()
    await db.refresh(student)
    return serialize_student(student)


@router.post("/students/{student_id}/reject")
async def reject_or_remove_student_approval(
    student_id: str,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(StudentProfile).where(StudentProfile.id == student_id))
    student = res.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    name = student.full_name
    user_id = student.user_id

    await _log_audit(
        db,
        admin,
        "REMOVE_STUDENT",
        "StudentProfile",
        student.id,
        f"Removed student {name} and revoked portal access.",
        request,
    )
    await _purge_student_records(db, student_id, user_id)
    await db.commit()
    return {"message": f"Student {name} removed permanently."}


@router.patch("/students/{student_id}")
async def admin_update_student(
    student_id: str,
    payload: AdminStudentUpdate,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(StudentProfile).where(StudentProfile.id == student_id))
    student = res.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    old_vals = {"full_name": student.full_name, "roll_number": student.roll_number, "status": student.status}
    updates = payload.model_dump(exclude_unset=True)

    if "class_id" in updates and updates["class_id"]:
        cls_res = await db.execute(select(ClassRoom).where(ClassRoom.id == updates["class_id"]))
        cls_obj = cls_res.scalar_one_or_none()
        if cls_obj:
            student.class_name = cls_obj.name

    for k, v in updates.items():
        setattr(student, k, v)

    if "status" in updates or "approval_status" in updates:
        u_res = await db.execute(select(User).where(User.id == student.user_id))
        u_obj = u_res.scalar_one_or_none()
        if u_obj:
            if student.status == "INACTIVE":
                u_obj.approval_status = "REMOVED"
            elif student.approval_status == "APPROVED":
                u_obj.approval_status = "APPROVED"

    await _log_audit(
        db,
        admin,
        "UPDATE_STUDENT",
        "StudentProfile",
        student.id,
        f"Updated profile for {student.full_name} ({student.class_name}-{student.section}).",
        request,
        old_vals,
        updates,
    )
    await db.commit()
    await db.refresh(student)
    return serialize_student(student)


@router.delete("/students/{student_id}")
async def admin_delete_student(
    student_id: str,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(StudentProfile).where(StudentProfile.id == student_id))
    student = res.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    name = student.full_name
    roll = student.roll_number
    uid = student.user_id

    await _log_audit(
        db,
        admin,
        "DELETE_STUDENT",
        "StudentProfile",
        student_id,
        f"Removed student {name} (Roll #{roll}) and deleted login access.",
        request,
    )
    await _purge_student_records(db, student_id, uid)
    await db.commit()
    return {"message": f"Student {name} removed successfully."}


@router.post("/classes/{class_id}/toggle-lock")
async def toggle_class_roll_lock(
    class_id: str,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(ClassRoom).where(ClassRoom.id == class_id))
    cls = res.scalar_one_or_none()
    if not cls:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found.")

    new_state = not cls.is_roll_locked
    cls.is_roll_locked = new_state
    cls.locked_at = datetime.utcnow() if new_state else None
    cls.locked_by = admin.email if new_state else None

    await _log_audit(
        db,
        admin,
        "LOCK_ROLL_NUMBERS" if new_state else "UNLOCK_ROLL_NUMBERS",
        "ClassRoom",
        cls.id,
        f"{'Locked' if new_state else 'Unlocked'} roll numbers for {cls.name}.",
        request,
    )
    await db.commit()
    await db.refresh(cls)
    return serialize_class(cls)


@router.post("/classes/{class_id}/recalculate-rolls")
async def recalculate_rolls(
    class_id: str,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    section: str = "A",
    academic_year: str = "2025-2026",
):
    count = await RollNumberService.recalculate_class_section_alphabetically(db, class_id, section, academic_year)
    await _log_audit(
        db,
        admin,
        "REGENERATE_ROLL_NUMBERS",
        "ClassRoom",
        class_id,
        f"Manually recalculated alphabetical roll numbers for {class_id} Sec-{section} ({count} students).",
        request,
    )
    await db.commit()
    st_res = await db.execute(select(StudentProfile).where(StudentProfile.class_id == class_id, StudentProfile.section == section))
    return {
        "message": f"Recalculated {count} roll numbers.",
        "students": [serialize_student(s) for s in st_res.scalars().all()],
    }


# ----------------------------------------------------------------------------
# TEACHER MANAGEMENT (CREATE, APPROVE, UPDATE, REMOVE)
# ----------------------------------------------------------------------------
@router.get("/teachers")
async def list_teachers(
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(TeacherProfile).order_by(TeacherProfile.created_at.desc()))
    return [serialize_teacher(t) for t in res.scalars().all()]


@router.post("/teachers")
async def admin_create_teacher(
    payload: TeacherCreate,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    email = payload.email.lower().strip()
    ex = await db.execute(select(User).where(User.email == email))
    if ex.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A user with this email already exists.")

    raw_pw = payload.password if payload.password and len(payload.password) >= 10 else secrets.token_urlsafe(16)
    user = User(
        email=email,
        password_hash=hash_password(raw_pw),
        role="TEACHER",
        is_active=True,
        approval_status="APPROVED",
    )
    db.add(user)
    await db.flush()

    teacher = TeacherProfile(
        user_id=user.id,
        email=email,
        employee_id=payload.employee_id or f"FAC-{secrets.randbelow(899) + 100}",
        full_name=payload.full_name,
        designation=payload.designation,
        department=payload.department,
        qualification=payload.qualification,
        phone=payload.phone,
        office_location=payload.office_location,
        office_hours=payload.office_hours,
        bio=payload.bio,
        photo_url=payload.photo_url or "https://images.unsplash.com/photo-1560250097-0b93528c311a?auto=format&fit=crop&w=400&q=80",
        assigned_classes_json=payload.assigned_classes,
        assigned_subjects_json=payload.assigned_subjects,
        is_mentor=payload.is_mentor,
        status="ACTIVE",
        approval_status="APPROVED",
    )
    db.add(teacher)
    await db.flush()

    await _log_audit(
        db,
        admin,
        "CREATE_TEACHER",
        "TeacherProfile",
        teacher.id,
        f"Added faculty member {teacher.full_name} ({teacher.department}).",
        request,
    )
    await db.commit()
    await db.refresh(teacher)
    return serialize_teacher(teacher)


@router.post("/teachers/{teacher_id}/approve")
async def approve_teacher(
    teacher_id: str,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(TeacherProfile).where(TeacherProfile.id == teacher_id))
    teacher = res.scalar_one_or_none()
    if not teacher:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher not found.")

    u_res = await db.execute(select(User).where(User.id == teacher.user_id))
    u_obj = u_res.scalar_one_or_none()

    teacher.approval_status = "APPROVED"
    teacher.status = "ACTIVE"
    if u_obj:
        u_obj.approval_status = "APPROVED"
        u_obj.is_active = True

    await _log_audit(
        db,
        admin,
        "APPROVE_TEACHER",
        "TeacherProfile",
        teacher.id,
        f"Approved faculty registration for {teacher.full_name} ({teacher.department}).",
        request,
    )
    await db.commit()
    await db.refresh(teacher)
    return serialize_teacher(teacher)


@router.patch("/teachers/{teacher_id}")
async def update_teacher(
    teacher_id: str,
    payload: TeacherUpdate,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(TeacherProfile).where(TeacherProfile.id == teacher_id))
    teacher = res.scalar_one_or_none()
    if not teacher:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "assigned_classes" in updates:
        teacher.assigned_classes_json = updates.pop("assigned_classes")
    if "assigned_subjects" in updates:
        teacher.assigned_subjects_json = updates.pop("assigned_subjects")
    for k, v in updates.items():
        setattr(teacher, k, v)

    await _log_audit(
        db,
        admin,
        "UPDATE_TEACHER",
        "TeacherProfile",
        teacher.id,
        f"Updated faculty profile for {teacher.full_name}.",
        request,
    )
    await db.commit()
    await db.refresh(teacher)
    return serialize_teacher(teacher)


@router.delete("/teachers/{teacher_id}")
async def delete_teacher(
    teacher_id: str,
    request: Request,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(TeacherProfile).where(TeacherProfile.id == teacher_id))
    teacher = res.scalar_one_or_none()
    if not teacher:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher not found.")

    name = teacher.full_name
    uid = teacher.user_id

    await _log_audit(
        db,
        admin,
        "REMOVE_TEACHER",
        "TeacherProfile",
        teacher_id,
        f"Removed faculty member {name} and revoked portal access.",
        request,
    )
    await db.execute(delete(TeacherProfile).where(TeacherProfile.id == teacher_id))
    if uid:
        await db.execute(delete(OtpCode).where(OtpCode.user_id == uid))
        await db.execute(delete(User).where(User.id == uid))
    await db.commit()
    return {"message": f"Teacher {name} removed successfully."}


@router.get("/audit-logs")
async def list_audit_logs(
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(250))
    return [serialize_audit(a) for a in res.scalars().all()]
