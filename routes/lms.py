from datetime import datetime
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from core.database import get_async_db
from core.deps import get_current_user, require_staff, require_student
from models.user import User
from models.academic import StudentProfile, TeacherProfile
from models.content import SchoolEvent, SchoolAnnouncement
from models.lms import (
    Course,
    Chapter,
    VideoLesson,
    StudentLessonProgress,
    ClassTimetable,
    AttendanceRecord,
    LeaveApplication,
    Assignment,
    AssignmentSubmission,
    MentorMeetingLog,
    MentorMeetingRequest,
)
from models.audit import AuditLog
from schemas.lms import (
    CourseCreate,
    CourseUpdate,
    ChapterCreate,
    ChapterUpdate,
    VideoLessonCreate,
    VideoLessonUpdate,
    LessonProgressToggle,
    TimetableSaveRequest,
    AttendanceBatchRequest,
    LeaveApplicationCreate,
    LeaveReviewRequest,
    AssignmentCreate,
    AssignmentUpdate,
    AssignmentSubmitRequest,
    GradeSubmissionRequest,
    AssignMentorRequest,
    MentorMeetingRequestCreate,
    MentorMeetingRequestUpdate,
    MentorMeetingLogCreate,
)
from services.serializers import (
    serialize_course,
    serialize_chapter,
    serialize_video,
    serialize_progress,
    serialize_timetable,
    serialize_attendance,
    serialize_leave,
    serialize_announcement,
    serialize_event,
    serialize_assignment,
    serialize_submission,
    serialize_mentor_from_teacher,
    serialize_mentor_log,
    serialize_mentor_request,
)

router = APIRouter()


@router.get("/bootstrap")
async def get_lms_bootstrap(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    """
    Authenticated LMS bootstrap scoped strictly by role:
    - STUDENT: receives their own class curriculum, timetable, own attendance/leaves,
      own submissions, own mentor logs/requests, and school announcements/calendar.
    - ADMIN / TEACHER: receives full institutional LMS records.
    """
    courses_res = await db.execute(select(Course))
    chapters_res = await db.execute(select(Chapter).order_by(Chapter.chapter_number))
    videos_res = await db.execute(select(VideoLesson).order_by(VideoLesson.lesson_number))
    tt_res = await db.execute(select(ClassTimetable))
    ann_res = await db.execute(select(SchoolAnnouncement).order_by(SchoolAnnouncement.date.desc()))
    evt_res = await db.execute(select(SchoolEvent).order_by(SchoolEvent.start_date))
    asg_res = await db.execute(select(Assignment).order_by(Assignment.due_date.desc()))
    mentors_res = await db.execute(
        select(TeacherProfile).where(
            TeacherProfile.is_mentor == True,
            TeacherProfile.approval_status == "APPROVED",
            TeacherProfile.status == "ACTIVE",
        )
    )

    if current_user.role == "STUDENT":
        st_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
        student = st_res.scalar_one_or_none()
        sid = student.id if student else "__none__"

        prog_res = await db.execute(select(StudentLessonProgress).where(StudentLessonProgress.student_id == sid))
        att_res = await db.execute(select(AttendanceRecord).where(AttendanceRecord.student_id == sid).order_by(AttendanceRecord.date.desc()))
        leave_res = await db.execute(select(LeaveApplication).where(LeaveApplication.student_id == sid).order_by(LeaveApplication.applied_at.desc()))
        subm_res = await db.execute(select(AssignmentSubmission).where(AssignmentSubmission.student_id == sid))
        log_res = await db.execute(select(MentorMeetingLog).where(MentorMeetingLog.student_id == sid).order_by(MentorMeetingLog.meeting_date.desc()))
        req_res = await db.execute(select(MentorMeetingRequest).where(MentorMeetingRequest.student_id == sid).order_by(MentorMeetingRequest.created_at.desc()))
    else:
        prog_res = await db.execute(select(StudentLessonProgress))
        att_res = await db.execute(select(AttendanceRecord).order_by(AttendanceRecord.date.desc()))
        leave_res = await db.execute(select(LeaveApplication).order_by(LeaveApplication.applied_at.desc()))
        subm_res = await db.execute(select(AssignmentSubmission))
        log_res = await db.execute(select(MentorMeetingLog).order_by(MentorMeetingLog.meeting_date.desc()))
        req_res = await db.execute(select(MentorMeetingRequest).order_by(MentorMeetingRequest.created_at.desc()))

    return {
        "courses": [serialize_course(c) for c in courses_res.scalars().all()],
        "chapters": [serialize_chapter(ch) for ch in chapters_res.scalars().all()],
        "video_lessons": [serialize_video(v) for v in videos_res.scalars().all()],
        "lesson_progress": [serialize_progress(p) for p in prog_res.scalars().all()],
        "timetables": [serialize_timetable(t) for t in tt_res.scalars().all()],
        "attendance_records": [serialize_attendance(a) for a in att_res.scalars().all()],
        "leave_applications": [serialize_leave(l) for l in leave_res.scalars().all()],
        "announcements": [serialize_announcement(an) for an in ann_res.scalars().all()],
        "events": [serialize_event(ev) for ev in evt_res.scalars().all()],
        "assignments": [serialize_assignment(asg) for asg in asg_res.scalars().all()],
        "assignment_submissions": [serialize_submission(sb) for sb in subm_res.scalars().all()],
        "mentors": [serialize_mentor_from_teacher(m) for m in mentors_res.scalars().all()],
        "mentor_meeting_logs": [serialize_mentor_log(lg) for lg in log_res.scalars().all()],
        "mentor_meeting_requests": [serialize_mentor_request(rq) for rq in req_res.scalars().all()],
    }


# ----------------------------------------------------------------------------
# COURSES, CHAPTERS, VIDEO LESSONS & PROGRESS
# ----------------------------------------------------------------------------
@router.post("/courses", status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: CourseCreate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    obj = Course(**payload.model_dump())
    db.add(obj)
    db.add(AuditLog(admin_id=staff.id, admin_email=staff.email, action="CREATE_COURSE", target_entity="Course", target_id="new", changes_summary=f"Created course {payload.title} for {payload.class_name}", ip_address="127.0.0.1"))
    await db.commit()
    await db.refresh(obj)
    return serialize_course(obj)


@router.patch("/courses/{course_id}")
async def update_course(
    course_id: str,
    payload: CourseUpdate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(Course).where(Course.id == course_id))
    obj = res.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Course not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return serialize_course(obj)


@router.delete("/courses/{course_id}")
async def delete_course(
    course_id: str,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    await db.execute(delete(VideoLesson).where(VideoLesson.course_id == course_id))
    await db.execute(delete(Chapter).where(Chapter.course_id == course_id))
    await db.execute(delete(Course).where(Course.id == course_id))
    await db.commit()
    return {"message": "Course and associated lessons removed."}


@router.post("/chapters", status_code=status.HTTP_201_CREATED)
async def create_chapter(
    payload: ChapterCreate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    obj = Chapter(**payload.model_dump())
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return serialize_chapter(obj)


@router.patch("/chapters/{chapter_id}")
async def update_chapter(
    chapter_id: str,
    payload: ChapterUpdate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(Chapter).where(Chapter.id == chapter_id))
    obj = res.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Chapter not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return serialize_chapter(obj)


@router.delete("/chapters/{chapter_id}")
async def delete_chapter(
    chapter_id: str,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    await db.execute(delete(VideoLesson).where(VideoLesson.chapter_id == chapter_id))
    await db.execute(delete(Chapter).where(Chapter.id == chapter_id))
    await db.commit()
    return {"message": "Chapter deleted."}


@router.post("/videos", status_code=status.HTTP_201_CREATED)
async def create_video(
    payload: VideoLessonCreate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    obj = VideoLesson(**payload.model_dump())
    db.add(obj)
    db.add(AuditLog(admin_id=staff.id, admin_email=staff.email, action="UPLOAD_VIDEO_LESSON", target_entity="VideoLesson", target_id="new", changes_summary=f"Uploaded video lecture: {payload.title}", ip_address="127.0.0.1"))
    await db.commit()
    await db.refresh(obj)
    return serialize_video(obj)


@router.patch("/videos/{video_id}")
async def update_video(
    video_id: str,
    payload: VideoLessonUpdate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(VideoLesson).where(VideoLesson.id == video_id))
    obj = res.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Video lesson not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return serialize_video(obj)


@router.delete("/videos/{video_id}")
async def delete_video(
    video_id: str,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    await db.execute(delete(VideoLesson).where(VideoLesson.id == video_id))
    await db.commit()
    return {"message": "Video lesson deleted."}


@router.post("/lesson-progress/toggle")
async def toggle_lesson_progress(
    payload: LessonProgressToggle,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    student_id = payload.student_id
    if current_user.role == "STUDENT":
        st_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
        st = st_res.scalar_one_or_none()
        if not st:
            raise HTTPException(status_code=404, detail="Student profile not found.")
        student_id = st.id
    elif not student_id:
        raise HTTPException(status_code=400, detail="student_id required.")

    res = await db.execute(
        select(StudentLessonProgress).where(
            StudentLessonProgress.student_id == student_id,
            StudentLessonProgress.lesson_id == payload.lesson_id,
        )
    )
    existing = res.scalar_one_or_none()
    now_iso = datetime.utcnow().isoformat() + "Z"
    if existing:
        existing.is_completed = not existing.is_completed
        existing.last_watched_at = now_iso
        obj = existing
    else:
        obj = StudentLessonProgress(
            student_id=student_id,
            lesson_id=payload.lesson_id,
            is_completed=True,
            last_watched_at=now_iso,
        )
        db.add(obj)

    await db.commit()
    await db.refresh(obj)
    return serialize_progress(obj)


# ----------------------------------------------------------------------------
# TIMETABLE
# ----------------------------------------------------------------------------
@router.put("/timetables")
async def save_timetable(
    payload: TimetableSaveRequest,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(
        select(ClassTimetable).where(
            ClassTimetable.class_id == payload.class_id,
            ClassTimetable.section == payload.section,
        )
    )
    existing = res.scalar_one_or_none()
    now_iso = datetime.utcnow().isoformat() + "Z"
    if existing:
        existing.weekly_schedule_json = payload.weekly_schedule
        existing.updated_at = now_iso
        existing.updated_by = staff.email
        obj = existing
    else:
        obj = ClassTimetable(
            id=payload.id or f"tt_{payload.class_id}_{payload.section}",
            class_id=payload.class_id,
            class_name=payload.class_name,
            section=payload.section,
            academic_year=payload.academic_year,
            weekly_schedule_json=payload.weekly_schedule,
            updated_at=now_iso,
            updated_by=staff.email,
        )
        db.add(obj)

    db.add(AuditLog(admin_id=staff.id, admin_email=staff.email, action="SAVE_TIMETABLE", target_entity="ClassTimetable", target_id=obj.id, changes_summary=f"Saved weekly timetable for {payload.class_name} Sec-{payload.section}", ip_address="127.0.0.1"))
    await db.commit()
    await db.refresh(obj)
    return serialize_timetable(obj)


# ----------------------------------------------------------------------------
# ATTENDANCE & LEAVE APPLICATIONS
# ----------------------------------------------------------------------------
@router.post("/attendance/batch")
async def mark_attendance_batch(
    payload: AttendanceBatchRequest,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    await db.execute(
        delete(AttendanceRecord).where(
            AttendanceRecord.class_id == payload.class_id,
            AttendanceRecord.section == payload.section,
            AttendanceRecord.date == payload.date,
        )
    )
    created = []
    for e in payload.entries:
        rec = AttendanceRecord(
            id=f"att_{payload.date}_{e.student_id}",
            student_id=e.student_id,
            student_name=e.student_name,
            roll_number=e.roll_number,
            class_id=payload.class_id,
            section=payload.section,
            date=payload.date,
            status=e.status,
            remarks=e.remarks,
            marked_by=staff.email,
        )
        db.add(rec)
        created.append(rec)

    db.add(AuditLog(admin_id=staff.id, admin_email=staff.email, action="MARK_ATTENDANCE", target_entity="AttendanceRecord", target_id=payload.class_id, changes_summary=f"Marked attendance for {payload.class_id}-{payload.section} on {payload.date} ({len(created)} records).", ip_address="127.0.0.1"))
    await db.commit()
    return [serialize_attendance(r) for r in created]


@router.post("/leaves", status_code=status.HTTP_201_CREATED)
async def submit_leave(
    payload: LeaveApplicationCreate,
    current_user: Annotated[User, Depends(require_student)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    st_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    student = st_res.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found.")

    leave = LeaveApplication(
        student_id=student.id,
        student_name=student.full_name,
        class_id=student.class_id,
        section=student.section,
        start_date=payload.start_date,
        end_date=payload.end_date,
        reason_type=payload.reason_type,
        reason=payload.reason,
        status="PENDING",
    )
    db.add(leave)
    await db.commit()
    await db.refresh(leave)
    return serialize_leave(leave)


@router.patch("/leaves/{leave_id}")
async def review_leave(
    leave_id: str,
    payload: LeaveReviewRequest,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(LeaveApplication).where(LeaveApplication.id == leave_id))
    leave = res.scalar_one_or_none()
    if not leave:
        raise HTTPException(status_code=404, detail="Leave application not found.")
    leave.status = payload.status
    leave.reviewed_by = staff.email
    db.add(AuditLog(admin_id=staff.id, admin_email=staff.email, action="REVIEW_LEAVE", target_entity="LeaveApplication", target_id=leave.id, changes_summary=f"{payload.status} leave application for {leave.student_name}.", ip_address="127.0.0.1"))
    await db.commit()
    await db.refresh(leave)
    return serialize_leave(leave)


# ----------------------------------------------------------------------------
# ASSIGNMENTS & SUBMISSIONS
# ----------------------------------------------------------------------------
@router.post("/assignments", status_code=status.HTTP_201_CREATED)
async def create_assignment(
    payload: AssignmentCreate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    obj = Assignment(**payload.model_dump())
    db.add(obj)
    db.add(AuditLog(admin_id=staff.id, admin_email=staff.email, action="CREATE_ASSIGNMENT", target_entity="Assignment", target_id="new", changes_summary=f"Created assignment '{payload.title}' for {payload.class_name}.", ip_address="127.0.0.1"))
    await db.commit()
    await db.refresh(obj)
    return serialize_assignment(obj)


@router.patch("/assignments/{assignment_id}")
async def update_assignment(
    assignment_id: str,
    payload: AssignmentUpdate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(Assignment).where(Assignment.id == assignment_id))
    obj = res.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return serialize_assignment(obj)


@router.delete("/assignments/{assignment_id}")
async def delete_assignment(
    assignment_id: str,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    await db.execute(delete(AssignmentSubmission).where(AssignmentSubmission.assignment_id == assignment_id))
    await db.execute(delete(Assignment).where(Assignment.id == assignment_id))
    await db.commit()
    return {"message": "Assignment deleted."}


@router.post("/assignments/submit", status_code=status.HTTP_201_CREATED)
async def submit_assignment(
    payload: AssignmentSubmitRequest,
    current_user: Annotated[User, Depends(require_student)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    st_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    student = st_res.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found.")

    ex_res = await db.execute(
        select(AssignmentSubmission).where(
            AssignmentSubmission.assignment_id == payload.assignment_id,
            AssignmentSubmission.student_id == student.id,
        )
    )
    existing = ex_res.scalar_one_or_none()
    now_iso = datetime.utcnow().isoformat() + "Z"
    if existing:
        existing.file_name = payload.file_name
        existing.file_url = payload.file_url
        existing.notes = payload.notes
        existing.submitted_at = now_iso
        existing.status = "SUBMITTED"
        obj = existing
    else:
        obj = AssignmentSubmission(
            assignment_id=payload.assignment_id,
            student_id=student.id,
            student_name=student.full_name,
            roll_number=student.roll_number or 0,
            class_id=student.class_id,
            section=student.section,
            submitted_at=now_iso,
            file_name=payload.file_name,
            file_url=payload.file_url,
            notes=payload.notes,
            status="SUBMITTED",
        )
        db.add(obj)

    await db.commit()
    await db.refresh(obj)
    return serialize_submission(obj)


@router.patch("/submissions/{submission_id}/grade")
async def grade_submission(
    submission_id: str,
    payload: GradeSubmissionRequest,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(AssignmentSubmission).where(AssignmentSubmission.id == submission_id))
    subm = res.scalar_one_or_none()
    if not subm:
        raise HTTPException(status_code=404, detail="Submission not found.")
    subm.status = "GRADED"
    subm.marks_awarded = payload.marks_awarded
    subm.feedback = payload.feedback
    subm.graded_at = datetime.utcnow().isoformat() + "Z"
    subm.graded_by = staff.email
    db.add(AuditLog(admin_id=staff.id, admin_email=staff.email, action="GRADE_ASSIGNMENT", target_entity="AssignmentSubmission", target_id=subm.id, changes_summary=f"Graded submission by {subm.student_name}: {payload.marks_awarded} marks.", ip_address="127.0.0.1"))
    await db.commit()
    await db.refresh(subm)
    return serialize_submission(subm)


# ----------------------------------------------------------------------------
# MENTOR-MENTEE ADVISORY SYSTEM
# ----------------------------------------------------------------------------
@router.post("/mentors/assign-class")
async def assign_mentor_class(
    payload: AssignMentorRequest,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(TeacherProfile).where(TeacherProfile.id == payload.mentor_id))
    mentor = res.scalar_one_or_none()
    if not mentor:
        raise HTTPException(status_code=404, detail="Faculty mentor not found.")
    classes = list(mentor.assigned_classes_json or [])
    if payload.class_id not in classes:
        classes.append(payload.class_id)
        mentor.assigned_classes_json = classes
    mentor.is_mentor = True
    await db.commit()
    await db.refresh(mentor)
    return serialize_mentor_from_teacher(mentor)


@router.post("/mentors/requests", status_code=status.HTTP_201_CREATED)
async def create_mentor_request(
    payload: MentorMeetingRequestCreate,
    current_user: Annotated[User, Depends(require_student)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    st_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    student = st_res.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found.")
    obj = MentorMeetingRequest(
        student_id=student.id,
        student_name=student.full_name,
        mentor_id=payload.mentor_id,
        requested_date=payload.requested_date,
        preferred_time=payload.preferred_time,
        topic=payload.topic,
        message=payload.message,
        status="PENDING",
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return serialize_mentor_request(obj)


@router.patch("/mentors/requests/{req_id}")
async def update_mentor_request(
    req_id: str,
    payload: MentorMeetingRequestUpdate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(MentorMeetingRequest).where(MentorMeetingRequest.id == req_id))
    obj = res.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Mentor request not found.")
    obj.status = payload.status
    if payload.response_notes is not None:
        obj.response_notes = payload.response_notes
    await db.commit()
    await db.refresh(obj)
    return serialize_mentor_request(obj)


@router.post("/mentors/logs", status_code=status.HTTP_201_CREATED)
async def create_mentor_log(
    payload: MentorMeetingLogCreate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    obj = MentorMeetingLog(
        mentor_id=payload.mentor_id,
        student_id=payload.student_id,
        student_name=payload.student_name,
        meeting_date=payload.meeting_date,
        agenda=payload.agenda,
        discussion_summary=payload.discussion_summary,
        action_items_json=payload.action_items,
        next_meeting_date=payload.next_meeting_date,
    )
    db.add(obj)
    db.add(AuditLog(admin_id=staff.id, admin_email=staff.email, action="ADD_MENTOR_LOG", target_entity="MentorMeetingLog", target_id="new", changes_summary=f"Recorded mentoring log for {payload.student_name}: {payload.agenda}", ip_address="127.0.0.1"))
    await db.commit()
    await db.refresh(obj)
    return serialize_mentor_log(obj)
