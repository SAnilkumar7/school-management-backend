from datetime import datetime
from typing import Any, Dict


def _iso(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.isoformat() + "Z"
    return str(val)


def serialize_user(u: Any) -> Dict[str, Any]:
    return {
        "id": u.id,
        "email": u.email,
        "role": u.role,
        "is_active": u.is_active,
        "approval_status": u.approval_status,
        "created_at": _iso(u.created_at),
    }


def serialize_class(c: Any) -> Dict[str, Any]:
    return {
        "id": c.id,
        "numeric_grade": c.numeric_grade,
        "name": c.name,
        "sections": c.sections_json or ["A", "B", "C"],
        "is_roll_locked": c.is_roll_locked,
        "locked_at": _iso(c.locked_at),
        "locked_by": c.locked_by,
    }


def serialize_subject(s: Any) -> Dict[str, Any]:
    return {
        "id": s.id,
        "code": s.code,
        "name": s.name,
        "max_marks": s.max_marks,
        "pass_marks": s.pass_marks,
    }


def serialize_exam(e: Any) -> Dict[str, Any]:
    return {
        "id": e.id,
        "name": e.name,
        "academic_year": e.academic_year,
        "start_date": e.start_date,
        "end_date": e.end_date,
    }


def serialize_student(st: Any) -> Dict[str, Any]:
    return {
        "id": st.id,
        "user_id": st.user_id,
        "email": st.email or "",
        "full_name": st.full_name,
        "academic_year": st.academic_year,
        "class_id": st.class_id,
        "class_name": st.class_name,
        "section": st.section,
        "roll_number": st.roll_number,
        "date_of_birth": st.date_of_birth,
        "gender": st.gender,
        "guardian_name": st.guardian_name,
        "guardian_phone": st.guardian_phone,
        "address": st.address,
        "photo_url": st.photo_url,
        "is_profile_completed": st.is_profile_completed,
        "status": st.status,
        "approval_status": st.approval_status,
        "created_at": _iso(st.created_at),
        "updated_at": _iso(st.updated_at),
    }


def serialize_teacher(t: Any) -> Dict[str, Any]:
    return {
        "id": t.id,
        "user_id": t.user_id,
        "email": t.email,
        "employee_id": t.employee_id,
        "full_name": t.full_name,
        "designation": t.designation,
        "department": t.department,
        "qualification": t.qualification,
        "phone": t.phone,
        "office_location": t.office_location,
        "office_hours": t.office_hours,
        "bio": t.bio,
        "photo_url": t.photo_url,
        "assigned_classes": t.assigned_classes_json or [],
        "assigned_subjects": t.assigned_subjects_json or [],
        "is_mentor": t.is_mentor,
        "status": t.status,
        "approval_status": t.approval_status,
        "created_at": _iso(t.created_at),
        "updated_at": _iso(t.updated_at),
    }


def serialize_mentor_from_teacher(t: Any) -> Dict[str, Any]:
    return {
        "id": t.id,
        "full_name": t.full_name,
        "designation": t.designation,
        "department": t.department,
        "email": t.email,
        "phone": t.phone,
        "office_location": t.office_location,
        "office_hours": t.office_hours,
        "bio": t.bio,
        "photo_url": t.photo_url or "https://images.unsplash.com/photo-1560250097-0b93528c311a?auto=format&fit=crop&w=400&q=80",
        "assigned_classes": t.assigned_classes_json or [],
    }


def serialize_batch(b: Any) -> Dict[str, Any]:
    return {
        "id": b.id,
        "academic_year": b.academic_year,
        "class_id": b.class_id,
        "class_name": b.class_name,
        "section": b.section,
        "exam_id": b.exam_id,
        "exam_name": b.exam_name,
        "status": b.status,
        "version": b.version,
        "total_students": b.total_students,
        "passed_students": b.passed_students,
        "published_at": _iso(b.published_at),
        "published_by": b.published_by,
        "created_at": _iso(b.created_at),
        "updated_at": _iso(b.updated_at),
    }


def serialize_result(r: Any) -> Dict[str, Any]:
    return {
        "id": r.id,
        "student_id": r.student_id,
        "student_name": r.student_name,
        "roll_number": r.roll_number,
        "class_id": r.class_id,
        "section": r.section,
        "exam_id": r.exam_id,
        "subject_id": r.subject_id,
        "subject_name": r.subject_name,
        "max_marks": r.max_marks,
        "marks_obtained": r.marks_obtained,
        "grade": r.grade,
        "remarks": r.remarks,
        "is_pass": r.is_pass,
    }


def serialize_audit(a: Any) -> Dict[str, Any]:
    return {
        "id": a.id,
        "admin_id": a.admin_id,
        "admin_email": a.admin_email,
        "action": a.action,
        "target_entity": a.target_entity,
        "target_id": a.target_id,
        "changes_summary": a.changes_summary,
        "old_values": a.old_values,
        "new_values": a.new_values,
        "ip_address": a.ip_address,
        "created_at": _iso(a.created_at),
    }


def serialize_activity(a: Any) -> Dict[str, Any]:
    return {
        "id": a.id,
        "title": a.title,
        "category": a.category,
        "date": a.date,
        "summary": a.summary,
        "description": a.description,
        "image_url": a.image_url,
        "featured": a.featured,
    }


def serialize_event(e: Any) -> Dict[str, Any]:
    return {
        "id": e.id,
        "title": e.title,
        "category": e.category,
        "start_date": e.start_date,
        "end_date": e.end_date,
        "location": e.location,
        "description": e.description,
        "target_audience": e.target_audience,
    }


def serialize_slide(s: Any) -> Dict[str, Any]:
    return {
        "id": s.id,
        "title": s.title,
        "subtitle": s.subtitle,
        "badge": s.badge,
        "image_url": s.image_url,
        "cta_text": s.cta_text,
        "cta_action": s.cta_action,
        "is_active": s.is_active,
        "display_order": s.display_order,
    }


def serialize_story(st: Any) -> Dict[str, Any]:
    return {
        "id": st.id,
        "name": st.name,
        "batch_year": st.batch_year,
        "current_achievement": st.current_achievement,
        "testimonial": st.testimonial,
        "photo_url": st.photo_url,
        "category": st.category,
    }


def serialize_announcement(an: Any) -> Dict[str, Any]:
    return {
        "id": an.id,
        "title": an.title,
        "target_class": an.target_class,
        "priority": an.priority,
        "category": an.category,
        "date": an.date,
        "author": an.author,
        "content": an.content,
        "attachment_name": an.attachment_name,
        "attachment_url": an.attachment_url,
    }


def serialize_course(c: Any) -> Dict[str, Any]:
    return {
        "id": c.id,
        "class_id": c.class_id,
        "class_name": c.class_name,
        "subject_id": c.subject_id,
        "subject_name": c.subject_name,
        "code": c.code,
        "title": c.title,
        "description": c.description,
        "instructor_name": c.instructor_name,
        "instructor_email": c.instructor_email,
        "total_chapters": c.total_chapters,
        "thumbnail_url": c.thumbnail_url,
    }


def serialize_chapter(ch: Any) -> Dict[str, Any]:
    return {
        "id": ch.id,
        "course_id": ch.course_id,
        "chapter_number": ch.chapter_number,
        "title": ch.title,
        "description": ch.description,
        "duration_total": ch.duration_total,
    }


def serialize_video(v: Any) -> Dict[str, Any]:
    return {
        "id": v.id,
        "chapter_id": v.chapter_id,
        "course_id": v.course_id,
        "class_id": v.class_id,
        "lesson_number": v.lesson_number,
        "title": v.title,
        "duration_minutes": v.duration_minutes,
        "video_url": v.video_url,
        "description": v.description,
        "lecture_notes_url": v.lecture_notes_url,
        "resources_count": v.resources_count,
        "is_published": v.is_published,
        "created_at": v.created_at,
    }


def serialize_progress(p: Any) -> Dict[str, Any]:
    return {
        "student_id": p.student_id,
        "lesson_id": p.lesson_id,
        "is_completed": p.is_completed,
        "last_watched_at": p.last_watched_at,
    }


def serialize_timetable(t: Any) -> Dict[str, Any]:
    return {
        "id": t.id,
        "class_id": t.class_id,
        "class_name": t.class_name,
        "section": t.section,
        "academic_year": t.academic_year,
        "weekly_schedule": t.weekly_schedule_json or [],
        "updated_at": t.updated_at,
        "updated_by": t.updated_by,
    }


def serialize_attendance(a: Any) -> Dict[str, Any]:
    return {
        "id": a.id,
        "student_id": a.student_id,
        "student_name": a.student_name,
        "roll_number": a.roll_number,
        "class_id": a.class_id,
        "section": a.section,
        "date": a.date,
        "status": a.status,
        "remarks": a.remarks,
        "marked_by": a.marked_by,
    }


def serialize_leave(l: Any) -> Dict[str, Any]:
    return {
        "id": l.id,
        "student_id": l.student_id,
        "student_name": l.student_name,
        "class_id": l.class_id,
        "section": l.section,
        "start_date": l.start_date,
        "end_date": l.end_date,
        "reason_type": l.reason_type,
        "reason": l.reason,
        "status": l.status,
        "applied_at": l.applied_at,
        "reviewed_by": l.reviewed_by,
    }


def serialize_assignment(a: Any) -> Dict[str, Any]:
    return {
        "id": a.id,
        "class_id": a.class_id,
        "class_name": a.class_name,
        "section": a.section,
        "subject_id": a.subject_id,
        "subject_name": a.subject_name,
        "title": a.title,
        "description": a.description,
        "assigned_date": a.assigned_date,
        "due_date": a.due_date,
        "max_marks": a.max_marks,
        "attachment_url": a.attachment_url,
        "teacher_name": a.teacher_name,
        "status": a.status,
    }


def serialize_submission(s: Any) -> Dict[str, Any]:
    return {
        "id": s.id,
        "assignment_id": s.assignment_id,
        "student_id": s.student_id,
        "student_name": s.student_name,
        "roll_number": s.roll_number,
        "class_id": s.class_id,
        "section": s.section,
        "submitted_at": s.submitted_at,
        "file_name": s.file_name,
        "file_url": s.file_url,
        "notes": s.notes,
        "status": s.status,
        "marks_awarded": s.marks_awarded,
        "feedback": s.feedback,
        "graded_at": s.graded_at,
        "graded_by": s.graded_by,
    }


def serialize_mentor_log(l: Any) -> Dict[str, Any]:
    return {
        "id": l.id,
        "mentor_id": l.mentor_id,
        "student_id": l.student_id,
        "student_name": l.student_name,
        "meeting_date": l.meeting_date,
        "agenda": l.agenda,
        "discussion_summary": l.discussion_summary,
        "action_items": l.action_items_json or [],
        "next_meeting_date": l.next_meeting_date,
    }


def serialize_mentor_request(r: Any) -> Dict[str, Any]:
    return {
        "id": r.id,
        "student_id": r.student_id,
        "student_name": r.student_name,
        "mentor_id": r.mentor_id,
        "requested_date": r.requested_date,
        "preferred_time": r.preferred_time,
        "topic": r.topic,
        "message": r.message,
        "status": r.status,
        "created_at": r.created_at,
        "response_notes": r.response_notes,
    }
