import secrets
from datetime import datetime, timedelta
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.security import hash_password
from models.user import User
from models.academic import ClassRoom, Subject, ExamTerm, StudentProfile, TeacherProfile
from models.result import ResultBatch, StudentResult
from models.content import (
    SchoolActivity,
    SchoolEvent,
    HeroSlide,
    StudentStory,
    SchoolAnnouncement,
)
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


def _compute_grade(marks: float) -> str:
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


def _default_week_schedule():
    return [
        {
            "day": "MONDAY",
            "periods": [
                {"id": "p_mon_1", "period_number": 1, "start_time": "08:30 AM", "end_time": "09:20 AM", "subject_id": "sub_math", "subject_name": "Mathematics", "teacher_name": "Dr. Robert Vance", "room_number": "Room 204"},
                {"id": "p_mon_2", "period_number": 2, "start_time": "09:25 AM", "end_time": "10:15 AM", "subject_id": "sub_sci", "subject_name": "General Science", "teacher_name": "Prof. Eleanor Woods", "room_number": "Science Lab B"},
                {"id": "p_mon_3", "period_number": 3, "start_time": "10:35 AM", "end_time": "11:25 AM", "subject_id": "sub_eng", "subject_name": "English Language", "teacher_name": "Ms. Clara Hughes", "room_number": "Room 204"},
                {"id": "p_mon_4", "period_number": 4, "start_time": "11:30 AM", "end_time": "12:20 PM", "subject_id": "sub_soc", "subject_name": "Social Studies", "teacher_name": "Mr. Rajiv Nair", "room_number": "Room 204"},
                {"id": "p_mon_5", "period_number": 5, "start_time": "01:05 PM", "end_time": "01:55 PM", "subject_id": "sub_cs", "subject_name": "Computer Applications", "teacher_name": "Mr. Alan Chen", "room_number": "Computer Lab 1"},
                {"id": "p_mon_6", "period_number": 6, "start_time": "02:00 PM", "end_time": "02:50 PM", "subject_id": "sub_pe", "subject_name": "Physical Education", "teacher_name": "Coach Marcus Reed", "room_number": "Sports Complex"},
            ],
        },
        {
            "day": "TUESDAY",
            "periods": [
                {"id": "p_tue_1", "period_number": 1, "start_time": "08:30 AM", "end_time": "09:20 AM", "subject_id": "sub_sci", "subject_name": "General Science (Physics)", "teacher_name": "Prof. Eleanor Woods", "room_number": "Science Lab B"},
                {"id": "p_tue_2", "period_number": 2, "start_time": "09:25 AM", "end_time": "10:15 AM", "subject_id": "sub_math", "subject_name": "Mathematics", "teacher_name": "Dr. Robert Vance", "room_number": "Room 204"},
                {"id": "p_tue_3", "period_number": 3, "start_time": "10:35 AM", "end_time": "11:25 AM", "subject_id": "sub_soc", "subject_name": "Social Studies (Geography)", "teacher_name": "Mr. Rajiv Nair", "room_number": "Room 204"},
                {"id": "p_tue_4", "period_number": 4, "start_time": "11:30 AM", "end_time": "12:20 PM", "subject_id": "sub_eng", "subject_name": "English Literature", "teacher_name": "Ms. Clara Hughes", "room_number": "Room 204"},
                {"id": "p_tue_5", "period_number": 5, "start_time": "01:05 PM", "end_time": "01:55 PM", "subject_id": "sub_math", "subject_name": "Mathematics Practice", "teacher_name": "Dr. Robert Vance", "room_number": "Room 204"},
                {"id": "p_tue_6", "period_number": 6, "start_time": "02:00 PM", "end_time": "02:50 PM", "subject_id": "sub_art", "subject_name": "Visual Arts & Design", "teacher_name": "Ms. Sarah Lin", "room_number": "Art Studio 3"},
            ],
        },
        {
            "day": "WEDNESDAY",
            "periods": [
                {"id": "p_wed_1", "period_number": 1, "start_time": "08:30 AM", "end_time": "09:20 AM", "subject_id": "sub_cs", "subject_name": "Computer Applications", "teacher_name": "Mr. Alan Chen", "room_number": "Computer Lab 1"},
                {"id": "p_wed_2", "period_number": 2, "start_time": "09:25 AM", "end_time": "10:15 AM", "subject_id": "sub_cs", "subject_name": "Coding Practical Lab", "teacher_name": "Mr. Alan Chen", "room_number": "Computer Lab 1"},
                {"id": "p_wed_3", "period_number": 3, "start_time": "10:35 AM", "end_time": "11:25 AM", "subject_id": "sub_math", "subject_name": "Mathematics", "teacher_name": "Dr. Robert Vance", "room_number": "Room 204"},
                {"id": "p_wed_4", "period_number": 4, "start_time": "11:30 AM", "end_time": "12:20 PM", "subject_id": "sub_sci", "subject_name": "General Science (Chemistry)", "teacher_name": "Prof. Eleanor Woods", "room_number": "Chemistry Lab"},
                {"id": "p_wed_5", "period_number": 5, "start_time": "01:05 PM", "end_time": "01:55 PM", "subject_id": "sub_eng", "subject_name": "English Language", "teacher_name": "Ms. Clara Hughes", "room_number": "Room 204"},
                {"id": "p_wed_6", "period_number": 6, "start_time": "02:00 PM", "end_time": "02:50 PM", "subject_id": "sub_lib", "subject_name": "Library & Research Period", "teacher_name": "Mrs. Davis", "room_number": "Central Library"},
            ],
        },
        {
            "day": "THURSDAY",
            "periods": [
                {"id": "p_thu_1", "period_number": 1, "start_time": "08:30 AM", "end_time": "09:20 AM", "subject_id": "sub_soc", "subject_name": "Social Studies (Civics)", "teacher_name": "Mr. Rajiv Nair", "room_number": "Room 204"},
                {"id": "p_thu_2", "period_number": 2, "start_time": "09:25 AM", "end_time": "10:15 AM", "subject_id": "sub_math", "subject_name": "Mathematics", "teacher_name": "Dr. Robert Vance", "room_number": "Room 204"},
                {"id": "p_thu_3", "period_number": 3, "start_time": "10:35 AM", "end_time": "11:25 AM", "subject_id": "sub_sci", "subject_name": "General Science (Biology)", "teacher_name": "Prof. Eleanor Woods", "room_number": "Bio Lab"},
                {"id": "p_thu_4", "period_number": 4, "start_time": "11:30 AM", "end_time": "12:20 PM", "subject_id": "sub_eng", "subject_name": "Creative Writing", "teacher_name": "Ms. Clara Hughes", "room_number": "Room 204"},
                {"id": "p_thu_5", "period_number": 5, "start_time": "01:05 PM", "end_time": "01:55 PM", "subject_id": "sub_pe", "subject_name": "Sports & Track Athletics", "teacher_name": "Coach Marcus Reed", "room_number": "Main Track"},
                {"id": "p_thu_6", "period_number": 6, "start_time": "02:00 PM", "end_time": "02:50 PM", "subject_id": "sub_cs", "subject_name": "Computer Applications", "teacher_name": "Mr. Alan Chen", "room_number": "Computer Lab 1"},
            ],
        },
        {
            "day": "FRIDAY",
            "periods": [
                {"id": "p_fri_1", "period_number": 1, "start_time": "08:30 AM", "end_time": "09:20 AM", "subject_id": "sub_math", "subject_name": "Mathematics Seminar", "teacher_name": "Dr. Robert Vance", "room_number": "Room 204"},
                {"id": "p_fri_2", "period_number": 2, "start_time": "09:25 AM", "end_time": "10:15 AM", "subject_id": "sub_sci", "subject_name": "Science Experiments & Viva", "teacher_name": "Prof. Eleanor Woods", "room_number": "Science Lab B"},
                {"id": "p_fri_3", "period_number": 3, "start_time": "10:35 AM", "end_time": "11:25 AM", "subject_id": "sub_soc", "subject_name": "Social Studies Seminar", "teacher_name": "Mr. Rajiv Nair", "room_number": "Room 204"},
                {"id": "p_fri_4", "period_number": 4, "start_time": "11:30 AM", "end_time": "12:20 PM", "subject_id": "sub_eng", "subject_name": "Debate & Public Speaking", "teacher_name": "Ms. Clara Hughes", "room_number": "Auditorium"},
                {"id": "p_fri_5", "period_number": 5, "start_time": "01:05 PM", "end_time": "01:55 PM", "subject_id": "sub_ment", "subject_name": "Mentor-Mentee Advisory Hour", "teacher_name": "Assigned Mentors", "room_number": "Advisory Rooms"},
                {"id": "p_fri_6", "period_number": 6, "start_time": "02:00 PM", "end_time": "02:50 PM", "subject_id": "sub_club", "subject_name": "Clubs & Co-Curriculars", "teacher_name": "Faculty Staff", "room_number": "Campus Wide"},
            ],
        },
    ]


async def ensure_initial_seed(db: AsyncSession) -> None:
    """Seeds initial AcademiaPro data cleanly if the database is empty."""
    # Optional env-configured SuperAdmin bootstrap (never uses hardcoded fallback password)
    if settings.ADMIN_EMAIL and settings.ADMIN_PASSWORD:
        existing_admin = await db.execute(
            select(User).where(User.email == settings.ADMIN_EMAIL.lower())
        )
        if not existing_admin.scalar_one_or_none():
            db.add(
                User(
                    id="adm_super_01",
                    email=settings.ADMIN_EMAIL.lower(),
                    password_hash=hash_password(settings.ADMIN_PASSWORD),
                    role="ADMIN",
                    is_active=True,
                    approval_status="APPROVED",
                )
            )
            await db.commit()

    class_count = await db.scalar(select(func.count()).select_from(ClassRoom))
    if class_count and class_count > 0:
        return

    # 1. Classes 1st to 12th
    for grade in range(1, 13):
        db.add(
            ClassRoom(
                id=f"cls_{grade}",
                numeric_grade=grade,
                name=f"Class {grade}",
                sections_json=["A", "B", "C"],
                is_roll_locked=(grade == 10),
                locked_at=datetime(2025, 8, 15, 9, 0, 0) if grade == 10 else None,
                locked_by="admin@academiapro.edu" if grade == 10 else None,
            )
        )

    # 2. Subjects
    subjects_data = [
        ("sub_math", "MATH101", "Mathematics", 100, 40),
        ("sub_sci", "SCI101", "General Science", 100, 40),
        ("sub_eng", "ENG101", "English Language & Lit", 100, 40),
        ("sub_soc", "SOC101", "Social Studies", 100, 40),
        ("sub_cs", "CS101", "Computer Applications", 100, 40),
    ]
    for sid, code, name, max_m, pass_m in subjects_data:
        db.add(Subject(id=sid, code=code, name=name, max_marks=max_m, pass_marks=pass_m))

    # 3. Exam Terms
    db.add(ExamTerm(id="exam_term1", name="Term 1 Mid-Term Examinations", academic_year="2025-2026", start_date="2025-10-10", end_date="2025-10-22"))
    db.add(ExamTerm(id="exam_term2", name="Annual Final Board Examinations", academic_year="2025-2026", start_date="2026-03-05", end_date="2026-03-20"))

    # 4. Seeded Students (Random high-entropy runtime hashes; demo button or registration flow used for login)
    students_seed = [
        ("usr_student_01", "stu_student_01", "aarav.sharma@academiapro.edu", "Aarav Sharma", 1, "2009-08-14", "MALE", "Rajesh Sharma", "+1 (555) 349-8812", "742 Evergreen Terrace, Springfield", "https://images.unsplash.com/photo-1539571696357-5a69c17a67c6?auto=format&fit=crop&w=250&q=80"),
        ("usr_02", "stu_02", "ananya.verma@academiapro.edu", "Ananya Verma", 2, "2009-11-20", "FEMALE", "Vikram Verma", "+1 (555) 892-1204", "12 Blossom Way, North Hills", None),
        ("usr_03", "stu_03", "david.miller@academiapro.edu", "David Miller", 3, "2009-03-12", "MALE", "Sarah Miller", "+1 (555) 234-9011", "88 Oakridge Road, Westville", None),
        ("usr_04", "stu_04", "fatima.zahra@academiapro.edu", "Fatima Zahra", 4, "2009-09-05", "FEMALE", "Tariq Zahra", "+1 (555) 778-9922", "304 Cedar Crescent, Metro City", None),
        ("usr_05", "stu_05", "ishaan.patel@academiapro.edu", "Ishaan Patel", 5, "2009-05-18", "MALE", "Ketan Patel", "+1 (555) 662-3310", "55 Pinecone Lane, Pine Valley", None),
        ("usr_06", "stu_06", "rohan.mehra@academiapro.edu", "Rohan Mehra", 6, "2009-07-29", "MALE", "Sunil Mehra", "+1 (555) 441-2890", "19 Elmwood Drive, Lakeview", None),
    ]
    for uid, sid, email, fname, roll, dob, gender, gname, gphone, addr, photo in students_seed:
        db.add(User(
            id=uid,
            email=email,
            password_hash=hash_password(secrets.token_urlsafe(24)),
            role="STUDENT",
            is_active=True,
            approval_status="APPROVED",
        ))
        db.add(StudentProfile(
            id=sid,
            user_id=uid,
            email=email,
            full_name=fname,
            academic_year="2025-2026",
            class_id="cls_10",
            class_name="Class 10",
            section="A",
            roll_number=roll,
            date_of_birth=dob,
            gender=gender,
            guardian_name=gname,
            guardian_phone=gphone,
            address=addr,
            photo_url=photo,
            is_profile_completed=True,
            status="ACTIVE",
            approval_status="APPROVED",
        ))

    # 5. Seeded Teachers & Faculty Mentors
    teachers_seed = [
        ("usr_tch_vance", "men_vance", "r.vance@academiapro.edu", "FAC-101", "Dr. Robert Vance, Ph.D.", "Senior Faculty & Academic Advisory Chair", "Department of Mathematics", "Ph.D. Mathematics", "+1 (555) 019-2831", "Faculty Block B, Suite 204", "Mondays & Thursdays: 03:00 PM – 04:30 PM", "24 years in secondary and higher collegiate mathematics education. Specializes in analytical geometry, student academic mentoring, and national olympiad coaching.", "https://images.unsplash.com/photo-1560250097-0b93528c311a?auto=format&fit=crop&w=400&q=80", ["cls_10", "cls_12", "cls_9"], ["sub_math"], True),
        ("usr_tch_woods", "men_woods", "e.woods@academiapro.edu", "FAC-102", "Prof. Eleanor Woods, M.Sc.", "Dean of Natural Sciences & Student Welfare", "Department of Physics & Chemistry", "M.Sc. Applied Physics", "+1 (555) 019-2844", "Science Quad, Room 108", "Tuesdays & Fridays: 02:30 PM – 04:00 PM", "Passionate advocate of experiential STEM learning, research mentorship, and personal emotional balance for adolescent scholars.", "https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?auto=format&fit=crop&w=400&q=80", ["cls_9", "cls_10"], ["sub_sci"], True),
        ("usr_tch_hughes", "men_hughes", "c.hughes@academiapro.edu", "FAC-103", "Ms. Clara Hughes, M.A.", "Coordinator of Humanities & Career Counseling", "Department of English & Liberal Arts", "M.A. English Literature", "+1 (555) 019-2859", "Main Administration, Room 302", "Wednesdays: 01:00 PM – 03:30 PM", "Guidance counselor supporting collegiate university admissions, scholarship applications, and communicative rhetoric.", "https://images.unsplash.com/photo-1580894732444-8ecded7900cd?auto=format&fit=crop&w=400&q=80", ["cls_10", "cls_11", "cls_12"], ["sub_eng"], True),
        ("usr_tch_chen", "tch_chen", "a.chen@academiapro.edu", "FAC-104", "Mr. Alan Chen, B.Tech.", "Lead Computer Science Instructor", "Department of Computer Science", "B.Tech. Computer Engineering", "+1 (555) 019-2872", "Computer Lab 1, Block A", "Mondays & Wednesdays: 02:00 PM – 04:00 PM", "Specializes in Python algorithms, relational databases, and robotics hackathon coaching.", "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?auto=format&fit=crop&w=400&q=80", ["cls_10", "cls_11"], ["sub_cs"], True),
        ("usr_tch_nair", "tch_nair", "r.nair@academiapro.edu", "FAC-105", "Mr. Rajiv Nair, M.Phil.", "Senior Humanities & Civics Lecturer", "Department of Social Sciences", "M.Phil. Modern History", "+1 (555) 019-2885", "Faculty Block A, Room 112", "Thursdays: 02:00 PM – 04:00 PM", "Guides senior scholars through contemporary world history, civic institutions, and global economics.", "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?auto=format&fit=crop&w=400&q=80", ["cls_10", "cls_9"], ["sub_soc"], False),
    ]
    for uid, tid, email, empid, fname, desig, dept, qual, phone, loc, hrs, bio, photo, clss, subs, is_men in teachers_seed:
        db.add(User(
            id=uid,
            email=email,
            password_hash=hash_password(secrets.token_urlsafe(24)),
            role="TEACHER",
            is_active=True,
            approval_status="APPROVED",
        ))
        db.add(TeacherProfile(
            id=tid,
            user_id=uid,
            email=email,
            employee_id=empid,
            full_name=fname,
            designation=desig,
            department=dept,
            qualification=qual,
            phone=phone,
            office_location=loc,
            office_hours=hrs,
            bio=bio,
            photo_url=photo,
            assigned_classes_json=clss,
            assigned_subjects_json=subs,
            is_mentor=is_men,
            status="ACTIVE",
            approval_status="APPROVED",
        ))

    # 6. Result Batch & Results
    db.add(
        ResultBatch(
            id="batch_cls10_t1",
            academic_year="2025-2026",
            class_id="cls_10",
            class_name="Class 10",
            section="A",
            exam_id="exam_term1",
            exam_name="Term 1 Mid-Term Examinations",
            status="PUBLISHED",
            version=1,
            total_students=6,
            passed_students=5,
            published_at=datetime(2025, 11, 1, 14, 30, 0),
            published_by="admin@academiapro.edu",
        )
    )

    marks_distribution = {
        "stu_student_01": ("Aarav Sharma", 1, {"sub_math": 92, "sub_sci": 88, "sub_eng": 90, "sub_soc": 85, "sub_cs": 96}),
        "stu_02": ("Ananya Verma", 2, {"sub_math": 85, "sub_sci": 91, "sub_eng": 87, "sub_soc": 89, "sub_cs": 92}),
        "stu_03": ("David Miller", 3, {"sub_math": 72, "sub_sci": 68, "sub_eng": 75, "sub_soc": 70, "sub_cs": 80}),
        "stu_04": ("Fatima Zahra", 4, {"sub_math": 95, "sub_sci": 94, "sub_eng": 91, "sub_soc": 93, "sub_cs": 98}),
        "stu_05": ("Ishaan Patel", 5, {"sub_math": 32, "sub_sci": 38, "sub_eng": 52, "sub_soc": 44, "sub_cs": 58}),
        "stu_06": ("Rohan Mehra", 6, {"sub_math": 64, "sub_sci": 60, "sub_eng": 68, "sub_soc": 62, "sub_cs": 70}),
    }
    sub_lookup = {sid: (name, max_m, pass_m) for sid, _, name, max_m, pass_m in subjects_data}
    for stu_id, (sname, roll, scores) in marks_distribution.items():
        for sid, score in scores.items():
            sub_name, max_m, pass_m = sub_lookup[sid]
            is_pass = score >= pass_m
            db.add(
                StudentResult(
                    id=f"res_{stu_id}_{sid}",
                    student_id=stu_id,
                    student_name=sname,
                    roll_number=roll,
                    class_id="cls_10",
                    section="A",
                    exam_id="exam_term1",
                    subject_id=sid,
                    subject_name=sub_name,
                    max_marks=max_m,
                    marks_obtained=float(score),
                    grade=_compute_grade(float(score)),
                    is_pass=is_pass,
                    remarks="Satisfactory achievement" if is_pass else "Needs academic remediation",
                )
            )

    # 7. Activities, Events, Hero Slides, Stories, Announcements
    activities_seed = [
        ("act_01", "Inter-School Robotic Hackathon 2026", "STEM", "2026-02-14", "Senior STEM innovators secured 1st Prize for Autonomous Disaster Rescue Drone.", "Our high school robotics club competed against 42 institutions across the state. The team designed, coded, and showcased a quadcopter utilizing LIDAR-assisted obstacle navigation in simulated subterranean environments.", "https://images.unsplash.com/photo-1485827404703-89b55fcc595e?auto=format&fit=crop&w=800&q=80", True),
        ("act_02", "Annual State Track & Field Championship", "SPORTS", "2026-01-28", "AcademiaPro Athletics squad clinches 14 Gold medals in regional sprint events.", "Our junior and senior athletic squads showcased remarkable sportsmanship and determination at the National Stadium, establishing two new state records in the 4x100m relay.", "https://images.unsplash.com/photo-1461896836934-ffe607ba8211?auto=format&fit=crop&w=800&q=80", True),
        ("act_03", "Symphony & Theater Gala: Shakespeare Reimagined", "CULTURAL", "2025-12-18", "A breathtaking orchestral fusion performance attended by over 1,200 patrons.", "The performing arts department presented a three-act modern adaptation of The Tempest, featuring live orchestral compositions arranged entirely by student musicians.", "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?auto=format&fit=crop&w=800&q=80", False),
        ("act_04", "National Mathematics Olympiad Laurels", "ACADEMIC", "2025-11-20", "Five students qualify for the International Invitational Round.", "With intensive problem-solving workshops led by our senior faculty, five Class 11 and 12 scholars scored in the 99.8th national percentile in combinatorial analysis and number theory.", "https://images.unsplash.com/photo-1596495578065-6e0763fa1178?auto=format&fit=crop&w=800&q=80", False),
    ]
    for aid, title, cat, dt, summ, desc, img, feat in activities_seed:
        db.add(SchoolActivity(id=aid, title=title, category=cat, date=dt, summary=summ, description=desc, image_url=img, featured=feat))

    events_seed = [
        ("evt_01", "Annual Science Fair & Tech Expo", "COMPETITION", "2026-10-18", "2026-10-19", "Main Auditorium & STEM Complex", "Interactive exhibition of over 120 student research projects in renewable energy, biotechnology, and AI ethics.", "ALL"),
        ("evt_02", "Parent-Teacher Academic Review Conference", "MEETING", "2026-10-25", None, "Campus Classrooms 1st-12th", "Comprehensive 1-on-1 consultations evaluating Term 1 performance indicators, growth trajectories, and career guidance.", "PARENTS"),
        ("evt_03", "Term 2 Preparatory Mock Examinations", "EXAM", "2026-11-05", "2026-11-15", "Designated Examination Halls", "Mandatory standard syllabus mock examinations under full proctored board conditions.", "STUDENTS"),
    ]
    for eid, title, cat, sd, ed, loc, desc, aud in events_seed:
        db.add(SchoolEvent(id=eid, title=title, category=cat, start_date=sd, end_date=ed, location=loc, description=desc, target_audience=aud))

    slides_seed = [
        ("slide_01", "Nurturing Academic Excellence & Character Since 1984", "Admissions Open for Academic Session 2026–2027 • Kindergarten Through Senior Secondary", "ADMISSIONS 2026–2027", "https://images.unsplash.com/photo-1577896851231-70ef18881754?auto=format&fit=crop&w=1600&q=80", "Apply for Admission", "admissions", True, 1),
        ("slide_02", "State Champions in STEM Discovery & Robotics", "AcademiaPro student innovators secure 1st prize at the National Inter-School Science Fair", "STUDENT LAURELS", "https://images.unsplash.com/photo-1509062522246-3755977927d7?auto=format&fit=crop&w=1600&q=80", "Explore Co-Curriculars", "activities", True, 2),
        ("slide_03", "Joyful Classrooms, Caring Mentors & Olympic Sports", "Comprehensive 25-acre green campus fostering leadership, athletics, and cultural arts", "CAMPUS LIFE", "https://images.unsplash.com/photo-1526976668912-1a811878dd37?auto=format&fit=crop&w=1600&q=80", "Schedule Campus Tour", "contact", True, 3),
    ]
    for slid, title, sub, badge, img, cta, act, active, order in slides_seed:
        db.add(HeroSlide(id=slid, title=title, subtitle=sub, badge=badge, image_url=img, cta_text=cta, cta_action=act, is_active=active, display_order=order))

    stories_seed = [
        ("story_01", "Priya Sharma", "Class of 2024", "Computer Science Scholar at MIT", "AcademiaPro gave me the scientific curiosity, faculty mentorship, and foundation in algorithmic thinking that made transitioning to top-tier university research effortless.", "https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=400&q=80", "STEM"),
        ("story_02", "Marcus Vance", "Class of 2023", "Pre-Med Honors Scholar at Johns Hopkins", "The hands-on laboratory experiments and personal attention from my chemistry and biology teachers instilled a true passion for clinical medicine and healthcare.", "https://images.unsplash.com/photo-1539571696357-5a69c17a67c6?auto=format&fit=crop&w=400&q=80", "ACADEMIC"),
        ("story_03", "Aisha Patel", "Class of 2025", "National Debate Champion & Stanford Matriculant", "Our collegiate debating society and literature seminars taught me to articulate complex viewpoints with empathy, poise, and intellectual rigor.", "https://images.unsplash.com/photo-1517841905240-472988babdf9?auto=format&fit=crop&w=400&q=80", "ARTS"),
        ("story_04", "David Chen", "Class of 2024", "National Swimming Gold Medalist & Cornell Scholar", "Balancing rigorous board academics with 5:00 AM swim team practices was only possible because our coaches and academic advisors supported every step of my journey.", "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?auto=format&fit=crop&w=400&q=80", "ATHLETICS"),
    ]
    for stid, name, yr, ach, test, p_url, cat in stories_seed:
        db.add(StudentStory(id=stid, name=name, batch_year=yr, current_achievement=ach, testimonial=test, photo_url=p_url, category=cat))

    announcements_seed = [
        ("ann_01", "Mid-Term Examination Hall Tickets & Examination Code of Conduct 2025–26", "ALL", "URGENT", "EXAMINATION", "2025-10-02", "Controller of Examinations", "All candidates must bring their official institutional identity card and printed hall ticket to every session. Programmable calculators, smartwatches, and electronic gadgets are strictly banned inside examination halls. Reporting time is 08:00 AM sharp.", "Exam_Guidelines_Term1_2025.pdf", "#download-exam-guidelines"),
        ("ann_02", "Annual Regional Science Congress & STEM Exhibition Registrations", "cls_10", "HIGH", "ACADEMIC", "2025-10-06", "Department of Natural Sciences", "Class 10 students are invited to submit experimental prototypes and research abstracts for the National Children’s Science Congress. Shortlisted teams will receive lab mentorship and sponsorship for materials.", "STEM_Congress_EntryForm.pdf", "#download-stem-form"),
        ("ann_03", "Parent-Teacher Academic Review Consultation (Term 1 Mid-Cycle)", "ALL", "NORMAL", "CIRCULAR", "2025-10-10", "Principal Sarah Jenkins", "Dear Parents & Guardians, the Term 1 parent-teacher meetings will take place on Saturday, October 25 from 09:00 AM to 01:30 PM. Time slots can be reserved via the parent portal or by contacting class mentors.", None, None),
        ("ann_04", "Inter-House Athletics Meet & Swimming Trials Selection", "ALL", "NORMAL", "SPORTS", "2025-10-14", "Director of Physical Education", "Track and field trials for 100m, 400m, relay, high jump, and 50m freestyle swimming will commence this Thursday at 03:00 PM on the Main Olympic Track. Proper sporting gear required.", None, None),
        ("ann_05", "Class 10 Board Mathematics Olympiad Intensive Workshops", "cls_10", "HIGH", "ACADEMIC", "2025-10-18", "Dr. Robert Vance", "Special zero-hour problem solving clinics on Number Theory and Coordinate Geometry will be hosted every Wednesday at 07:45 AM in Room 204. Handouts and past Olympiad papers will be provided.", None, None),
    ]
    for anid, title, tgt, prio, cat, dt, auth, content, att_name, att_url in announcements_seed:
        db.add(SchoolAnnouncement(id=anid, title=title, target_class=tgt, priority=prio, category=cat, date=dt, author=auth, content=content, attachment_name=att_name, attachment_url=att_url))

    # 8. Courses, Chapters, Video Lessons, Progress
    courses_seed = [
        ("crs_c10_math", "cls_10", "Class 10", "sub_math", "Mathematics", "MATH-10", "Advanced Secondary Mathematics", "Comprehensive curriculum covering Real Numbers, Polynomials, Linear Equations, Trigonometry, and Coordinate Geometry.", "Dr. Robert Vance, Ph.D.", "r.vance@academiapro.edu", 5, "https://images.unsplash.com/photo-1635070041078-e363dbe005cb?auto=format&fit=crop&w=600&q=80"),
        ("crs_c10_sci", "cls_10", "Class 10", "sub_sci", "General Science", "SCI-10", "Integrated Physics, Chemistry & Biology", "Hands-on experimental science examining Chemical Equations, Acids & Bases, Electricity, Magnetic Effects, and Cell Life Processes.", "Prof. Eleanor Woods, M.Sc.", "e.woods@academiapro.edu", 4, "https://images.unsplash.com/photo-1532094349884-543bc11b234d?auto=format&fit=crop&w=600&q=80"),
        ("crs_c10_cs", "cls_10", "Class 10", "sub_cs", "Computer Applications", "CS-10", "Computer Science & Python Fundamentals", "Computational thinking, algorithmic problem solving, Python programming syntax, data structures, and digital ethics.", "Mr. Alan Chen, B.Tech.", "a.chen@academiapro.edu", 3, "https://images.unsplash.com/photo-1517694712202-14dd9538aa97?auto=format&fit=crop&w=600&q=80"),
        ("crs_c10_eng", "cls_10", "Class 10", "sub_eng", "English Language & Lit", "ENG-10", "World Literature, Composition & Rhetoric", "Critical analysis of classic poetry, short fiction, dramatic texts, rhetorical argument writing, and formal presentations.", "Ms. Clara Hughes, M.A.", "c.hughes@academiapro.edu", 4, "https://images.unsplash.com/photo-1457369804613-52c61a468e7d?auto=format&fit=crop&w=600&q=80"),
        ("crs_c10_soc", "cls_10", "Class 10", "sub_soc", "Social Studies", "SOC-10", "Contemporary World History & Global Economics", "Industrial revolution, democratic institutions, global supply chains, sustainable development, and geopolitical structures.", "Mr. Rajiv Nair, M.Phil.", "r.nair@academiapro.edu", 4, "https://images.unsplash.com/photo-1447069387593-a5de0862481e?auto=format&fit=crop&w=600&q=80"),
        ("crs_c9_math", "cls_9", "Class 9", "sub_math", "Mathematics", "MATH-09", "Foundational Algebra & Coordinate Geometry", "Number Systems, Polynomial factors, Linear Equations in Two Variables, Lines and Angles, and Heron Formula.", "Dr. Robert Vance, Ph.D.", "r.vance@academiapro.edu", 3, "https://images.unsplash.com/photo-1509228468518-180dd4864904?auto=format&fit=crop&w=600&q=80"),
        ("crs_c12_math", "cls_12", "Class 12", "sub_math", "Mathematics", "MATH-12", "Higher Secondary Calculus & Vectors", "Relations, Inverse Trigonometric Functions, Matrices, Determinants, Continuity and Differentiability, Integrals.", "Dr. Robert Vance, Ph.D.", "r.vance@academiapro.edu", 5, "https://images.unsplash.com/photo-1596495578065-6e0763fa1178?auto=format&fit=crop&w=600&q=80"),
    ]
    for cid, clsid, clsname, subid, subname, code, title, desc, inst_name, inst_email, tot_ch, thumb in courses_seed:
        db.add(Course(id=cid, class_id=clsid, class_name=clsname, subject_id=subid, subject_name=subname, code=code, title=title, description=desc, instructor_name=inst_name, instructor_email=inst_email, total_chapters=tot_ch, thumbnail_url=thumb))

    chapters_seed = [
        ("ch_math_1", "crs_c10_math", 1, "Real Numbers & Euclidean Algorithm", "The fundamental theorem of arithmetic, proofs of irrationality of √2, √3, √5, and rational decimal expansions.", "1h 20m"),
        ("ch_math_2", "crs_c10_math", 2, "Polynomials & Algebraic Expressions", "Geometric zeroes of polynomials, relationship between roots and coefficients, and division algorithm for polynomials.", "1h 45m"),
        ("ch_math_3", "crs_c10_math", 3, "Pair of Linear Equations in Two Variables", "Graphical representation, algebraic solutions by substitution, elimination, and cross-multiplication methods.", "1h 30m"),
        ("ch_math_4", "crs_c10_math", 4, "Quadratic Equations & Discriminant Analysis", "Standard form, factorization, quadratic formula derivations, and solving real-world speed/work problems.", "1h 15m"),
        ("ch_math_5", "crs_c10_math", 5, "Trigonometric Ratios & Identities", "Definitions of sin, cos, tan, cot, sec, cosec on right triangles, trigonometric values at key angles, and standard identities.", "2h 10m"),
        ("ch_sci_1", "crs_c10_sci", 1, "Chemical Reactions and Equations", "Writing balanced chemical equations, combination, decomposition, displacement, double displacement, and oxidation-reduction reactions.", "1h 15m"),
        ("ch_sci_2", "crs_c10_sci", 2, "Electricity & Circuit Laws", "Electric potential, current, Ohms Law, resistance factors, series and parallel circuits, and heating effects of currents.", "1h 50m"),
        ("ch_sci_3", "crs_c10_sci", 3, "Acids, Bases and Salts", "Chemical properties of acids and bases, pH indicator scale, salts in daily life: baking soda, washing soda, and plaster of Paris.", "1h 10m"),
        ("ch_sci_4", "crs_c10_sci", 4, "Life Processes & Cellular Respiration", "Autotrophic and heterotrophic nutrition, human digestive tract, aerobic vs anaerobic respiration, transportation in plants and blood circulation.", "2h 00m"),
        ("ch_cs_1", "crs_c10_cs", 1, "Python Programming Foundations", "Variables, primitive data types, input/output operations, conditional statements (if/elif/else), and loop constructs.", "1h 25m"),
        ("ch_cs_2", "crs_c10_cs", 2, "Python Data Structures & Functions", "Working with Lists, Tuples, Dictionaries, String methods, modular functions, and exception handling.", "1h 40m"),
        ("ch_cs_3", "crs_c10_cs", 3, "Database Management with SQLite", "Relational database concepts, SQL queries (SELECT, INSERT, UPDATE, DELETE), primary keys, and table relationships.", "1h 15m"),
    ]
    for chid, crsid, num, title, desc, dur in chapters_seed:
        db.add(Chapter(id=chid, course_id=crsid, chapter_number=num, title=title, description=desc, duration_total=dur))

    videos_seed = [
        ("vid_m1_1", "ch_math_1", "crs_c10_math", "cls_10", 1, "Fundamental Theorem of Arithmetic & Prime Factor Trees", 24, "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4", "Every composite number can be expressed as a unique product of primes. We explore factor trees, HCF, and LCM calculations with step-by-step proofs.", "#download-notes-ch1-sec1", 3),
        ("vid_m1_2", "ch_math_1", "crs_c10_math", "cls_10", 2, "Contradiction Proofs: Proving √2 and √5 are Irrational", 28, "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ElephantsDream.mp4", "Detailed formal proof by contradiction demonstrating that √p is irrational when p is prime. Essential for standard board examinations.", "#download-notes-ch1-sec2", 2),
        ("vid_m1_3", "ch_math_1", "crs_c10_math", "cls_10", 3, "Decimal Terminating vs Non-Terminating Recurring Expansions", 28, "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4", "Inspecting denominators in the form 2^n * 5^m without long division to classify decimal expansions of rational numbers.", "#download-notes-ch1-sec3", 2),
        ("vid_m2_1", "ch_math_2", "crs_c10_math", "cls_10", 1, "Geometrical Meaning of Zeroes of Polynomials", 32, "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerEscapes.mp4", "Parabolic graphs, X-axis intersections, and geometric interpretation of zeroes for linear, quadratic, and cubic polynomials.", "#download-notes-ch2-sec1", 4),
        ("vid_m2_2", "ch_math_2", "crs_c10_math", "cls_10", 2, "Sum and Product of Roots in Quadratic Equations", 35, "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerFun.mp4", "Deriving α + β = -b/a and α * β = c/a, with comprehensive problem sets forming polynomials when roots are given.", "#download-notes-ch2-sec2", 3),
        ("vid_s1_1", "ch_sci_1", "crs_c10_sci", "cls_10", 1, "Balancing Chemical Equations & Law of Conservation of Mass", 25, "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerJoyBlazes.mp4", "Balancing chemical reactions step by step using stoichiometric coefficients and state symbols (s, l, g, aq).", "#download-notes-sci1-sec1", 3),
        ("vid_s1_2", "ch_sci_1", "crs_c10_sci", "cls_10", 2, "Redox Reactions: Oxidation, Reduction, and Reducing Agents", 30, "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerMeltdowns.mp4", "Real-world chemical oxidation in combustion, metallurgy, rusting of iron, and antioxidants used in packaged food.", "#download-notes-sci1-sec2", 2),
        ("vid_s2_1", "ch_sci_2", "crs_c10_sci", "cls_10", 1, "Ohms Law Verification and Resistance Factors", 35, "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/Sintel.mp4", "Laboratory circuit setup: Ammeter, voltmeter, rheostat, and relationship V = I * R with V-I linear slopes.", "#download-notes-sci2-sec1", 4),
        ("vid_cs1_1", "ch_cs_1", "crs_c10_cs", "cls_10", 1, "Python Syntax, Variables & Dynamic Typing", 26, "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/SubaruOutbackSeeTheWorld.mp4", "Installing Python 3, writing clean PEP8 scripts, understanding primitive types (int, float, str, bool), and standard input.", "#download-notes-cs1-sec1", 5),
        ("vid_cs1_2", "ch_cs_1", "crs_c10_cs", "cls_10", 2, "Conditional Branching & Iteration with While and For Loops", 34, "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/TearsOfSteel.mp4", "Control flow structures, range generator, nested loops, break and continue statements, and writing algorithmic prime checks.", "#download-notes-cs1-sec2", 3),
    ]
    for vid, chid, crsid, clsid, lnum, title, dur, vurl, desc, notes, rcnt in videos_seed:
        db.add(VideoLesson(id=vid, chapter_id=chid, course_id=crsid, class_id=clsid, lesson_number=lnum, title=title, duration_minutes=dur, video_url=vurl, description=desc, lecture_notes_url=notes, resources_count=rcnt, is_published=True))

    for vid in ("vid_m1_1", "vid_m1_2", "vid_s1_1", "vid_cs1_1"):
        db.add(StudentLessonProgress(student_id="stu_student_01", lesson_id=vid, is_completed=True))

    # 9. Timetables
    sched = _default_week_schedule()
    for tid, clsid, clsname, sec in [
        ("tt_cls_10_A", "cls_10", "Class 10", "A"),
        ("tt_cls_10_B", "cls_10", "Class 10", "B"),
        ("tt_cls_9_A", "cls_9", "Class 9", "A"),
        ("tt_cls_12_A", "cls_12", "Class 12", "A"),
    ]:
        db.add(ClassTimetable(id=tid, class_id=clsid, class_name=clsname, section=sec, academic_year="2025-2026", weekly_schedule_json=sched))

    # 10. Attendance (recent weekdays) & Leaves
    base_date = datetime(2025, 10, 1)
    for i in range(26):
        cur_date = base_date + timedelta(days=i)
        if cur_date.weekday() in (5, 6):
            continue
        d_str = cur_date.strftime("%Y-%m-%d")
        a_status, a_remark = "PRESENT", "Present on time"
        if i == 7:
            a_status, a_remark = "LATE", "Late by 12 mins (School bus traffic delay)"
        elif i == 13:
            a_status, a_remark = "EXCUSED", "Medical leave sanctioned by Dean"
        elif i == 21:
            a_status, a_remark = "LATE", "Late by 5 mins"

        db.add(AttendanceRecord(
            id=f"att_{d_str}_stu01",
            student_id="stu_student_01",
            student_name="Aarav Sharma",
            roll_number=1,
            class_id="cls_10",
            section="A",
            date=d_str,
            status=a_status,
            remarks=a_remark,
            marked_by="admin@academiapro.edu",
        ))
        db.add(AttendanceRecord(
            id=f"att_{d_str}_stu02",
            student_id="stu_02",
            student_name="Ananya Verma",
            roll_number=2,
            class_id="cls_10",
            section="A",
            date=d_str,
            status="ABSENT" if i == 4 else "PRESENT",
            remarks="Unexcused Absence" if i == 4 else "Present on time",
            marked_by="admin@academiapro.edu",
        ))

    db.add(LeaveApplication(
        id="leave_01",
        student_id="stu_student_01",
        student_name="Aarav Sharma",
        class_id="cls_10",
        section="A",
        start_date="2025-10-14",
        end_date="2025-10-14",
        reason_type="MEDICAL",
        reason="Dental appointment for bracket tightening. Medical prescription submitted to infirmary.",
        status="APPROVED",
        applied_at="2025-10-12T15:20:00Z",
        reviewed_by="admin@academiapro.edu",
    ))

    # 11. Assignments & Submissions
    assignments_seed = [
        ("asg_math_01", "cls_10", "Class 10", "ALL", "sub_math", "Mathematics", "Real Numbers & Polynomial Zeroes Practice Set", "Solve problems 1 through 15 from Chapter 1 and 2 review exercises. Show complete deductive reasoning for irrationality proofs.", "2025-10-05", "2025-10-18", 25, "#worksheet-math-c10.pdf", "Dr. Robert Vance", "ACTIVE"),
        ("asg_sci_01", "cls_10", "Class 10", "ALL", "sub_sci", "General Science", "Laboratory Report: Verification of Ohms Law & Resistance in Series", "Compile experimental voltage-current tables, plot V-I curve on graph paper, compute conductor resistivity, and answer discussion questions.", "2025-10-08", "2025-10-22", 20, "#ohms-law-lab-guidelines.pdf", "Prof. Eleanor Woods", "ACTIVE"),
        ("asg_cs_01", "cls_10", "Class 10", "ALL", "sub_cs", "Computer Applications", "Python Scripting Project: Student Marksheet Generator", "Implement a modular Python program utilizing dictionary collections, functions, and loop controls to calculate total marks, percentage, and assign grades.", "2025-10-12", "2025-10-28", 30, "#python-project-spec.pdf", "Mr. Alan Chen", "ACTIVE"),
        ("asg_eng_01", "cls_10", "Class 10", "ALL", "sub_eng", "English Language & Lit", "Literary Critique Essay: Rhetorical Strategies in Classical Drama", "Write a 750-word structured analytical essay investigating Antony’s funeral speech or Brutus’s philosophical rationale.", "2025-09-18", "2025-10-02", 25, None, "Ms. Clara Hughes", "CLOSED"),
    ]
    for asid, clsid, clsname, sec, subid, subname, title, desc, ad, dd, maxm, att, tname, st in assignments_seed:
        db.add(Assignment(id=asid, class_id=clsid, class_name=clsname, section=sec, subject_id=subid, subject_name=subname, title=title, description=desc, assigned_date=ad, due_date=dd, max_marks=maxm, attachment_url=att, teacher_name=tname, status=st))

    db.add(AssignmentSubmission(
        id="subm_01",
        assignment_id="asg_eng_01",
        student_id="stu_student_01",
        student_name="Aarav Sharma",
        roll_number=1,
        class_id="cls_10",
        section="A",
        submitted_at="2025-10-01T18:40:00Z",
        file_name="Aarav_Sharma_English_Critique_Essay.pdf",
        notes="Submitted on time. Formatted using MLA style with primary text references.",
        status="GRADED",
        marks_awarded=23,
        feedback="Outstanding textual commentary and insightful analysis of rhetorical cadence. Minor punctuation adjustments noted in margin.",
        graded_at="2025-10-04T11:00:00Z",
        graded_by="Ms. Clara Hughes",
    ))
    db.add(AssignmentSubmission(
        id="subm_02",
        assignment_id="asg_math_01",
        student_id="stu_student_01",
        student_name="Aarav Sharma",
        roll_number=1,
        class_id="cls_10",
        section="A",
        submitted_at="2025-10-16T20:15:00Z",
        file_name="Aarav_Sharma_RealNumbers_Worksheet.pdf",
        notes="All 15 problems solved with step-by-step proofs for problems 4, 7, and 12.",
        status="SUBMITTED",
    ))

    # 12. Mentor Meeting Logs & Requests
    db.add(MentorMeetingLog(
        id="log_01",
        mentor_id="men_vance",
        student_id="stu_student_01",
        student_name="Aarav Sharma",
        meeting_date="2025-09-12",
        agenda="Academic Year Roadmap & Math Olympiad Preparations",
        discussion_summary="Reviewed Aarav’s performance goals for Class 10 Board Examinations. Discussed time management balance between competitive athletics and intensive science lab projects.",
        action_items_json=[
            "Complete Chapter 1 and 2 polynomial revision problem sets by end of month.",
            "Maintain weekly study journal detailing 45-minute focused daily problem intervals.",
            "Schedule follow-up review ahead of Term 1 mid-term examinations.",
        ],
        next_meeting_date="2025-10-16",
    ))
    db.add(MentorMeetingLog(
        id="log_02",
        mentor_id="men_vance",
        student_id="stu_student_01",
        student_name="Aarav Sharma",
        meeting_date="2025-10-16",
        agenda="Mid-Term Exam Readiness & Physics Problem-Solving Strategies",
        discussion_summary="Evaluated mock test results in Physics and Chemistry. Identified Ohm’s Law numerical derivations as key area for consolidation.",
        action_items_json=[
            "Review formula cheat-sheet for electrical circuits and power calculations.",
            "Consult with Prof. Woods during Thursday science clinic.",
        ],
        next_meeting_date="2025-11-20",
    ))
    db.add(MentorMeetingRequest(
        id="req_01",
        student_id="stu_student_01",
        student_name="Aarav Sharma",
        mentor_id="men_vance",
        requested_date="2025-11-20",
        preferred_time="03:30 PM",
        topic="Career Pathway & Senior High Stream Selection (Science vs Engineering)",
        message="Hello Dr. Vance, I would like to consult with you regarding subject combinations for Class 11 (Pure Sciences with Computer Science versus Mathematics with Economics). Looking forward to your guidance.",
        status="ACCEPTED",
        created_at="2025-10-18T10:15:00Z",
        response_notes="Confirmed for Thursday, November 20 at 03:30 PM in Faculty Office 204. Bring your recent marksheet.",
    ))

    # 13. Initial Audit Logs
    db.add(AuditLog(
        id="aud_01",
        admin_id="adm_super_01",
        admin_email="admin@academiapro.edu",
        action="PUBLISH_RESULTS",
        target_entity="ResultBatch",
        target_id="batch_cls10_t1",
        changes_summary="Published Term 1 Mid-Term Examination results for Class 10 Section A (6 students).",
        ip_address="127.0.0.1",
        created_at=datetime(2025, 11, 1, 14, 30, 0),
    ))
    db.add(AuditLog(
        id="aud_02",
        admin_id="adm_super_01",
        admin_email="admin@academiapro.edu",
        action="LOCK_ROLL_NUMBERS",
        target_entity="ClassRoom",
        target_id="cls_10",
        changes_summary="Locked alphabetical roll numbers for Class 10. Future admissions will receive sequential numbers.",
        ip_address="127.0.0.1",
        created_at=datetime(2025, 8, 15, 9, 0, 0),
    ))

    await db.commit()
