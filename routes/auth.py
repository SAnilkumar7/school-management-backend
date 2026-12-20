from datetime import datetime, timedelta
import secrets
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from core.database import get_async_db
from core.config import settings
from core.security import hash_password, verify_password, hash_otp, create_access_token
from core.deps import get_current_user
from models.user import User, OtpCode, LoginAttempt
from models.academic import ClassRoom, StudentProfile, TeacherProfile
from schemas.auth import (
    RegisterInitiateRequest,
    VerifyOtpRequest,
    ResendOtpRequest,
    LoginRequest,
    AdminBootstrapRequest,
    DemoLoginRequest,
)
from services.email_service import get_email_service
from services.serializers import serialize_user, serialize_student, serialize_teacher

router = APIRouter()


async def _check_rate_limit(db: AsyncSession, email: str, max_attempts: int = 5, window_minutes: int = 15):
    window_start = datetime.utcnow() - timedelta(minutes=window_minutes)
    stmt = select(LoginAttempt).where(
        LoginAttempt.email == email.lower(),
        LoginAttempt.is_successful == False,
        LoginAttempt.attempted_at >= window_start,
    )
    res = await db.execute(stmt)
    failed_attempts = res.scalars().all()
    if len(failed_attempts) >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Account temporarily locked due to repeated failed attempts. Retry in {window_minutes} minutes.",
        )


async def _record_login_attempt(db: AsyncSession, email: str, ip: str, success: bool):
    attempt = LoginAttempt(email=email.lower(), ip_address=ip, is_successful=success)
    db.add(attempt)
    await db.commit()


def _set_auth_cookie(response: Response, token: str):
    response.set_cookie(
        key="academiapro_access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=(settings.ENVIRONMENT == "production"),
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.get("/admin/status")
async def get_admin_status(db: Annotated[AsyncSession, Depends(get_async_db)]):
    admin_count = await db.scalar(select(func.count()).select_from(User).where(User.role == "ADMIN"))
    return {
        "needs_setup": (admin_count or 0) == 0,
        "demo_mode": settings.ENVIRONMENT != "production",
    }


@router.post("/admin/bootstrap")
async def bootstrap_first_admin(
    payload: AdminBootstrapRequest,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    """
    One-time SuperAdmin setup when no ADMIN account exists in database.
    Locks immediately once an Admin exists or when ADMIN_PASSWORD env is provisioned.
    """
    admin_count = await db.scalar(select(func.count()).select_from(User).where(User.role == "ADMIN"))
    if (admin_count or 0) > 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator account is already initialized. Please use standard login.",
        )

    email_lower = payload.email.lower().strip()
    existing = await db.execute(select(User).where(User.email == email_lower))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email is already in use.")

    admin_user = User(
        id="adm_super_01",
        email=email_lower,
        password_hash=hash_password(payload.password),
        role="ADMIN",
        is_active=True,
        approval_status="APPROVED",
    )
    db.add(admin_user)
    await db.commit()
    await db.refresh(admin_user)

    token = create_access_token(subject=admin_user.id, role="ADMIN")
    _set_auth_cookie(response, token)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": serialize_user(admin_user),
        "message": "SuperAdmin account initialized securely.",
    }


@router.post("/register/initiate", status_code=status.HTTP_201_CREATED)
async def register_initiate(
    payload: RegisterInitiateRequest,
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    """
    Student or Teacher registration initiation:
    Creates pending unverified User + StudentProfile/TeacherProfile in PENDING approval state,
    and dispatches a 6-digit hashed OTP.
    """
    email_lower = payload.email.lower().strip()
    res = await db.execute(select(User).where(User.email == email_lower))
    existing = res.scalar_one_or_none()

    if existing and existing.is_active:
        if existing.approval_status == "PENDING":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This email is already verified and awaiting Administrator approval.",
            )
        if existing.approval_status == "REMOVED":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account was removed by an Administrator. Please contact Campus Office.",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An approved account already exists with this email address.",
        )

    pw_hash = hash_password(payload.password)
    if existing:
        existing.password_hash = pw_hash
        existing.role = payload.role
        existing.approval_status = "PENDING"
        user = existing
    else:
        user = User(
            email=email_lower,
            password_hash=pw_hash,
            role=payload.role,
            is_active=False,
            approval_status="PENDING",
        )
        db.add(user)
        await db.flush()

    display_name = payload.full_name.strip() or email_lower.split("@")[0].replace(".", " ").title()

    if payload.role == "STUDENT":
        cls_id = payload.class_id or "cls_10"
        cls_res = await db.execute(select(ClassRoom).where(ClassRoom.id == cls_id))
        cls_obj = cls_res.scalar_one_or_none()
        cls_name = cls_obj.name if cls_obj else cls_id

        st_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))
        st_prof = st_res.scalar_one_or_none()
        if st_prof:
            st_prof.full_name = display_name
            st_prof.email = email_lower
            st_prof.class_id = cls_id
            st_prof.class_name = cls_name
            st_prof.section = payload.section or "A"
            st_prof.approval_status = "PENDING"
            st_prof.status = "PENDING"
        else:
            db.add(
                StudentProfile(
                    user_id=user.id,
                    email=email_lower,
                    full_name=display_name,
                    academic_year="2025-2026",
                    class_id=cls_id,
                    class_name=cls_name,
                    section=payload.section or "A",
                    roll_number=None,
                    date_of_birth="2009-01-01",
                    gender="MALE",
                    guardian_name="Pending Update",
                    guardian_phone="Pending Update",
                    address="Campus Admissions Pending",
                    is_profile_completed=bool(payload.full_name.strip()),
                    status="PENDING",
                    approval_status="PENDING",
                )
            )
    else:
        t_res = await db.execute(select(TeacherProfile).where(TeacherProfile.user_id == user.id))
        t_prof = t_res.scalar_one_or_none()
        emp_id = f"FAC-{secrets.randbelow(900) + 100}"
        if t_prof:
            t_prof.full_name = display_name
            t_prof.email = email_lower
            t_prof.department = payload.department or "General Academics"
            t_prof.designation = payload.designation or "Faculty Lecturer"
            t_prof.qualification = payload.qualification or "M.Sc., B.Ed."
            t_prof.phone = payload.phone or ""
            t_prof.assigned_classes_json = payload.assigned_classes or ["cls_10"]
            t_prof.assigned_subjects_json = payload.assigned_subjects or ["sub_math"]
            t_prof.approval_status = "PENDING"
            t_prof.status = "PENDING"
        else:
            db.add(
                TeacherProfile(
                    user_id=user.id,
                    email=email_lower,
                    employee_id=emp_id,
                    full_name=display_name,
                    designation=payload.designation or "Faculty Lecturer",
                    department=payload.department or "General Academics",
                    qualification=payload.qualification or "M.Sc., B.Ed.",
                    phone=payload.phone or "",
                    assigned_classes_json=payload.assigned_classes or ["cls_10"],
                    assigned_subjects_json=payload.assigned_subjects or ["sub_math"],
                    is_mentor=True,
                    status="PENDING",
                    approval_status="PENDING",
                )
            )

    otp_plain = f"{secrets.randbelow(900000) + 100000}"
    otp_record = OtpCode(
        user_id=user.id,
        otp_hash=hash_otp(otp_plain),
        expires_at=datetime.utcnow() + timedelta(minutes=10),
    )
    db.add(otp_record)
    await db.commit()

    email_svc = get_email_service()
    await email_svc.send_otp_email(email_lower, otp_plain)

    resp = {
        "success": True,
        "message": f"Verification code dispatched to {email_lower}. Valid for 10 minutes.",
        "role": payload.role,
    }
    if settings.ENVIRONMENT != "production":
        resp["debug_otp"] = otp_plain
    return resp


@router.post("/register/resend-otp")
async def resend_otp(
    payload: ResendOtpRequest,
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    email_lower = payload.email.lower().strip()
    user_res = await db.execute(select(User).where(User.email == email_lower))
    user = user_res.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pending registration not found.")
    if user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account email is already verified.")

    latest_res = await db.execute(
        select(OtpCode)
        .where(OtpCode.user_id == user.id)
        .order_by(OtpCode.created_at.desc())
        .limit(1)
    )
    latest = latest_res.scalar_one_or_none()
    if latest:
        elapsed = (datetime.utcnow() - latest.created_at).total_seconds()
        if elapsed < 60:
            wait = int(60 - elapsed)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {wait}s before requesting a new verification code.",
            )
        latest.is_used = True

    otp_plain = f"{secrets.randbelow(900000) + 100000}"
    db.add(
        OtpCode(
            user_id=user.id,
            otp_hash=hash_otp(otp_plain),
            expires_at=datetime.utcnow() + timedelta(minutes=10),
        )
    )
    await db.commit()

    await get_email_service().send_otp_email(email_lower, otp_plain)
    resp = {"success": True, "message": f"A new 6-digit verification code was sent to {email_lower}."}
    if settings.ENVIRONMENT != "production":
        resp["debug_otp"] = otp_plain
    return resp


@router.post("/register/verify-otp")
async def verify_otp(
    payload: VerifyOtpRequest,
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    email_lower = payload.email.lower().strip()
    user_res = await db.execute(select(User).where(User.email == email_lower))
    user = user_res.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account registration not found.")

    otp_res = await db.execute(
        select(OtpCode)
        .where(OtpCode.user_id == user.id, OtpCode.is_used == False)
        .order_by(OtpCode.created_at.desc())
        .limit(1)
    )
    otp_rec = otp_res.scalar_one_or_none()

    if not otp_rec:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active verification code found. Request a new code.")
    if datetime.utcnow() > otp_rec.expires_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP has expired (10 minute limit). Please resend.")
    if otp_rec.attempts >= otp_rec.max_attempts:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Maximum verification attempts exceeded. Please restart registration.")

    if hash_otp(payload.otp_code.strip()) != otp_rec.otp_hash:
        otp_rec.attempts += 1
        await db.commit()
        rem = max(0, otp_rec.max_attempts - otp_rec.attempts)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Incorrect verification code. {rem} attempt(s) remaining.",
        )

    otp_rec.is_used = True
    user.is_active = True
    # Keep approval_status = "PENDING" until Admin explicitly approves!
    await db.commit()

    return {
        "success": True,
        "approval_required": user.approval_status != "APPROVED",
        "approval_status": user.approval_status,
        "role": user.role,
        "message": (
            "Email verified! Your registration has been submitted to the School Administrator for approval. "
            "You will be able to sign in once approved."
        ),
    }


async def _perform_portal_login(
    expected_role: str,
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession,
):
    client_ip = request.client.host if request.client else "unknown"
    email_lower = payload.email.lower().strip()
    max_att = 4 if expected_role == "ADMIN" else 5
    lock_mins = 20 if expected_role == "ADMIN" else 15
    await _check_rate_limit(db, email_lower, max_attempts=max_att, window_minutes=lock_mins)

    user_res = await db.execute(select(User).where(User.email == email_lower))
    user = user_res.scalar_one_or_none()

    if not user or user.role != expected_role or not verify_password(payload.password, user.password_hash):
        await _record_login_attempt(db, email_lower, client_ip, False)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email address or password.")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Email verification is incomplete. Please verify your OTP code first.")

    if user.approval_status == "REMOVED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your portal access has been revoked or removed by the Institution Administrator.",
        )

    if expected_role in ("STUDENT", "TEACHER") and user.approval_status != "APPROVED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is verified and awaiting Administrator approval before portal access is enabled.",
        )

    await _record_login_attempt(db, email_lower, client_ip, True)
    token = create_access_token(subject=user.id, role=user.role)
    _set_auth_cookie(response, token)

    student_obj = None
    teacher_obj = None
    if user.role == "STUDENT":
        s_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))
        st = s_res.scalar_one_or_none()
        if st:
            student_obj = serialize_student(st)
    elif user.role == "TEACHER":
        t_res = await db.execute(select(TeacherProfile).where(TeacherProfile.user_id == user.id))
        tch = t_res.scalar_one_or_none()
        if tch:
            teacher_obj = serialize_teacher(tch)

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": serialize_user(user),
        "student": student_obj,
        "teacher": teacher_obj,
    }


@router.post("/login/student")
async def login_student(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    return await _perform_portal_login("STUDENT", payload, request, response, db)


@router.post("/login/teacher")
async def login_teacher(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    return await _perform_portal_login("TEACHER", payload, request, response, db)


@router.post("/login/admin")
async def login_admin(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    return await _perform_portal_login("ADMIN", payload, request, response, db)


@router.post("/demo-login")
async def demo_login(
    payload: DemoLoginRequest,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    """Non-production quick preview login for seeded Student or Teacher accounts without hardcoded passwords."""
    if settings.ENVIRONMENT == "production":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Demo login disabled in production.")

    target_uid = "usr_student_01" if payload.role == "STUDENT" else "usr_tch_vance"
    res = await db.execute(select(User).where(User.id == target_uid))
    user = res.scalar_one_or_none()
    if not user or not user.is_active or user.approval_status != "APPROVED":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Demo account unavailable or removed by Admin.")

    token = create_access_token(subject=user.id, role=user.role)
    _set_auth_cookie(response, token)

    student_obj = None
    teacher_obj = None
    if user.role == "STUDENT":
        s_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))
        st = s_res.scalar_one_or_none()
        if st:
            student_obj = serialize_student(st)
    elif user.role == "TEACHER":
        t_res = await db.execute(select(TeacherProfile).where(TeacherProfile.user_id == user.id))
        tch = t_res.scalar_one_or_none()
        if tch:
            teacher_obj = serialize_teacher(tch)

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": serialize_user(user),
        "student": student_obj,
        "teacher": teacher_obj,
    }


@router.post("/refresh")
async def refresh_session(
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
):
    token = create_access_token(subject=current_user.id, role=current_user.role)
    _set_auth_cookie(response, token)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": serialize_user(current_user),
    }


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("academiapro_access_token")
    return {"message": "Session successfully terminated."}


@router.get("/me")
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    student_obj = None
    teacher_obj = None
    if current_user.role == "STUDENT":
        s_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
        st = s_res.scalar_one_or_none()
        if st:
            student_obj = serialize_student(st)
    elif current_user.role == "TEACHER":
        t_res = await db.execute(select(TeacherProfile).where(TeacherProfile.user_id == current_user.id))
        tch = t_res.scalar_one_or_none()
        if tch:
            teacher_obj = serialize_teacher(tch)

    return {
        "user": serialize_user(current_user),
        "student": student_obj,
        "teacher": teacher_obj,
    }
