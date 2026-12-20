from typing import List, Optional, Any
from pydantic import BaseModel, Field


class CourseCreate(BaseModel):
    class_id: str
    class_name: str
    subject_id: str
    subject_name: str
    code: str
    title: str
    description: str
    instructor_name: str
    instructor_email: str
    total_chapters: int = 1
    thumbnail_url: str


class CourseUpdate(BaseModel):
    class_id: Optional[str] = None
    class_name: Optional[str] = None
    subject_id: Optional[str] = None
    subject_name: Optional[str] = None
    code: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    instructor_name: Optional[str] = None
    instructor_email: Optional[str] = None
    total_chapters: Optional[int] = None
    thumbnail_url: Optional[str] = None


class ChapterCreate(BaseModel):
    course_id: str
    chapter_number: int
    title: str
    description: str
    duration_total: str = "1h 00m"


class ChapterUpdate(BaseModel):
    chapter_number: Optional[int] = None
    title: Optional[str] = None
    description: Optional[str] = None
    duration_total: Optional[str] = None


class VideoLessonCreate(BaseModel):
    chapter_id: str
    course_id: str
    class_id: str
    lesson_number: int
    title: str
    duration_minutes: int = 20
    video_url: str
    description: str
    lecture_notes_url: Optional[str] = None
    resources_count: int = 1
    is_published: bool = True


class VideoLessonUpdate(BaseModel):
    lesson_number: Optional[int] = None
    title: Optional[str] = None
    duration_minutes: Optional[int] = None
    video_url: Optional[str] = None
    description: Optional[str] = None
    lecture_notes_url: Optional[str] = None
    resources_count: Optional[int] = None
    is_published: Optional[bool] = None


class LessonProgressToggle(BaseModel):
    lesson_id: str
    student_id: Optional[str] = None


class TimetableSaveRequest(BaseModel):
    id: Optional[str] = None
    class_id: str
    class_name: str
    section: str
    academic_year: str = "2025-2026"
    weekly_schedule: List[Any] = Field(default_factory=list)


class AttendanceEntryInput(BaseModel):
    student_id: str
    student_name: str
    roll_number: int = 0
    status: str
    remarks: Optional[str] = None


class AttendanceBatchRequest(BaseModel):
    class_id: str
    section: str
    date: str
    entries: List[AttendanceEntryInput]


class LeaveApplicationCreate(BaseModel):
    start_date: str
    end_date: str
    reason_type: str
    reason: str
    student_id: Optional[str] = None


class LeaveReviewRequest(BaseModel):
    status: str  # "APPROVED" | "REJECTED"


class AnnouncementCreate(BaseModel):
    title: str
    target_class: str = "ALL"
    priority: str = "NORMAL"
    category: str = "ACADEMIC"
    date: str
    author: str
    content: str
    attachment_name: Optional[str] = None
    attachment_url: Optional[str] = None


class AnnouncementUpdate(BaseModel):
    title: Optional[str] = None
    target_class: Optional[str] = None
    priority: Optional[str] = None
    category: Optional[str] = None
    date: Optional[str] = None
    author: Optional[str] = None
    content: Optional[str] = None
    attachment_name: Optional[str] = None
    attachment_url: Optional[str] = None


class AssignmentCreate(BaseModel):
    class_id: str
    class_name: str
    section: str = "ALL"
    subject_id: str
    subject_name: str
    title: str
    description: str
    assigned_date: str
    due_date: str
    max_marks: int = 25
    attachment_url: Optional[str] = None
    teacher_name: str
    status: str = "ACTIVE"


class AssignmentUpdate(BaseModel):
    class_id: Optional[str] = None
    class_name: Optional[str] = None
    section: Optional[str] = None
    subject_id: Optional[str] = None
    subject_name: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    assigned_date: Optional[str] = None
    due_date: Optional[str] = None
    max_marks: Optional[int] = None
    attachment_url: Optional[str] = None
    teacher_name: Optional[str] = None
    status: Optional[str] = None


class AssignmentSubmitRequest(BaseModel):
    assignment_id: str
    file_name: str
    file_url: Optional[str] = None
    notes: Optional[str] = None


class GradeSubmissionRequest(BaseModel):
    marks_awarded: int
    feedback: str = ""


class AssignMentorRequest(BaseModel):
    mentor_id: str
    class_id: str


class MentorMeetingRequestCreate(BaseModel):
    mentor_id: str
    requested_date: str
    preferred_time: str
    topic: str
    message: str


class MentorMeetingRequestUpdate(BaseModel):
    status: str
    response_notes: Optional[str] = None


class MentorMeetingLogCreate(BaseModel):
    mentor_id: str
    student_id: str
    student_name: str
    meeting_date: str
    agenda: str
    discussion_summary: str
    action_items: List[str] = Field(default_factory=list)
    next_meeting_date: Optional[str] = None
