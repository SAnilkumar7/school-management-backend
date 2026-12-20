import uuid
from datetime import datetime
from sqlalchemy import String, Integer, Boolean, DateTime, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column
from models.base import Base


def gen_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("crs"))
    class_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    class_name: Mapped[str] = mapped_column(String(50), nullable=False)
    subject_id: Mapped[str] = mapped_column(String(64), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    instructor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    instructor_email: Mapped[str] = mapped_column(String(255), nullable=False)
    total_chapters: Mapped[int] = mapped_column(Integer, default=1)
    thumbnail_url: Mapped[str] = mapped_column(String(500), nullable=False)


class Chapter(Base):
    __tablename__ = "chapters"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("ch"))
    course_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    chapter_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    duration_total: Mapped[str] = mapped_column(String(40), default="1h 00m")


class VideoLesson(Base):
    __tablename__ = "video_lessons"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("vid"))
    chapter_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    course_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    class_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    lesson_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=20)
    video_url: Mapped[str] = mapped_column(String(600), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    lecture_notes_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    resources_count: Mapped[int] = mapped_column(Integer, default=1)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[str] = mapped_column(String(40), default=lambda: datetime.utcnow().isoformat())


class StudentLessonProgress(Base):
    __tablename__ = "student_lesson_progress"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("lp"))
    student_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    lesson_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=True)
    last_watched_at: Mapped[str] = mapped_column(String(40), default=lambda: datetime.utcnow().isoformat())


class ClassTimetable(Base):
    __tablename__ = "timetables"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("tt"))
    class_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    class_name: Mapped[str] = mapped_column(String(50), nullable=False)
    section: Mapped[str] = mapped_column(String(5), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), default="2025-2026")
    weekly_schedule_json: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[str] = mapped_column(String(40), default=lambda: datetime.utcnow().isoformat())
    updated_by: Mapped[str] = mapped_column(String(120), default="admin@academiapro.edu")


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("att"))
    student_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    student_name: Mapped[str] = mapped_column(String(120), nullable=False)
    roll_number: Mapped[int] = mapped_column(Integer, default=0)
    class_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    section: Mapped[str] = mapped_column(String(5), nullable=False)
    date: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    remarks: Mapped[str | None] = mapped_column(String(255), nullable=True)
    marked_by: Mapped[str] = mapped_column(String(120), default="admin@academiapro.edu")


class LeaveApplication(Base):
    __tablename__ = "leave_applications"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("leave"))
    student_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    student_name: Mapped[str] = mapped_column(String(120), nullable=False)
    class_id: Mapped[str] = mapped_column(String(64), nullable=False)
    section: Mapped[str] = mapped_column(String(5), nullable=False)
    start_date: Mapped[str] = mapped_column(String(20), nullable=False)
    end_date: Mapped[str] = mapped_column(String(20), nullable=False)
    reason_type: Mapped[str] = mapped_column(String(30), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    applied_at: Mapped[str] = mapped_column(String(40), default=lambda: datetime.utcnow().isoformat())
    reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("asg"))
    class_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    class_name: Mapped[str] = mapped_column(String(50), nullable=False)
    section: Mapped[str] = mapped_column(String(10), default="ALL")
    subject_id: Mapped[str] = mapped_column(String(64), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(100), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    assigned_date: Mapped[str] = mapped_column(String(20), nullable=False)
    due_date: Mapped[str] = mapped_column(String(20), nullable=False)
    max_marks: Mapped[int] = mapped_column(Integer, default=25)
    attachment_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    teacher_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")


class AssignmentSubmission(Base):
    __tablename__ = "assignment_submissions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("subm"))
    assignment_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    student_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    student_name: Mapped[str] = mapped_column(String(120), nullable=False)
    roll_number: Mapped[int] = mapped_column(Integer, default=0)
    class_id: Mapped[str] = mapped_column(String(64), nullable=False)
    section: Mapped[str] = mapped_column(String(5), nullable=False)
    submitted_at: Mapped[str] = mapped_column(String(40), default=lambda: datetime.utcnow().isoformat())
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="SUBMITTED")
    marks_awarded: Mapped[int | None] = mapped_column(Integer, nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    graded_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    graded_by: Mapped[str | None] = mapped_column(String(120), nullable=True)


class MentorMeetingLog(Base):
    __tablename__ = "mentor_meeting_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("log"))
    mentor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    student_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    student_name: Mapped[str] = mapped_column(String(120), nullable=False)
    meeting_date: Mapped[str] = mapped_column(String(20), nullable=False)
    agenda: Mapped[str] = mapped_column(String(255), nullable=False)
    discussion_summary: Mapped[str] = mapped_column(Text, nullable=False)
    action_items_json: Mapped[list] = mapped_column(JSON, default=list)
    next_meeting_date: Mapped[str | None] = mapped_column(String(20), nullable=True)


class MentorMeetingRequest(Base):
    __tablename__ = "mentor_meeting_requests"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("req"))
    student_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    student_name: Mapped[str] = mapped_column(String(120), nullable=False)
    mentor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    requested_date: Mapped[str] = mapped_column(String(20), nullable=False)
    preferred_time: Mapped[str] = mapped_column(String(30), nullable=False)
    topic: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    created_at: Mapped[str] = mapped_column(String(40), default=lambda: datetime.utcnow().isoformat())
    response_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
