import uuid
from datetime import datetime
from sqlalchemy import String, Integer, Boolean, ForeignKey, Index, DateTime, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from models.base import Base


def gen_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


class ClassRoom(Base):
    __tablename__ = "classes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("cls"))
    numeric_grade: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    sections_json: Mapped[list] = mapped_column(JSON, default=lambda: ["A", "B", "C"])
    is_roll_locked: Mapped[bool] = mapped_column(Boolean, default=False)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    locked_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    student_profiles = relationship("StudentProfile", back_populates="classroom")


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("sub"))
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    max_marks: Mapped[int] = mapped_column(Integer, default=100)
    pass_marks: Mapped[int] = mapped_column(Integer, default=40)


class ExamTerm(Base):
    __tablename__ = "exams"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("exam"))
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), default="2025-2026")
    start_date: Mapped[str] = mapped_column(String(20), nullable=False)
    end_date: Mapped[str] = mapped_column(String(20), nullable=False)


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("stu"))
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    full_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False, default="2025-2026")
    class_id: Mapped[str] = mapped_column(String(64), ForeignKey("classes.id"), nullable=False)
    class_name: Mapped[str] = mapped_column(String(50), nullable=False, default="Class 10")
    section: Mapped[str] = mapped_column(String(5), nullable=False, default="A")
    roll_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    date_of_birth: Mapped[str] = mapped_column(String(20), nullable=False, default="2009-01-01")
    gender: Mapped[str] = mapped_column(String(10), nullable=False, default="MALE")
    guardian_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    guardian_phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    address: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_profile_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")  # "ACTIVE" | "PENDING" | "INACTIVE"
    approval_status: Mapped[str] = mapped_column(String(20), default="PENDING")  # "PENDING" | "APPROVED" | "REMOVED"
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="student_profile")
    classroom = relationship("ClassRoom", back_populates="student_profiles")
    results = relationship("StudentResult", back_populates="student", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_student_class_section", "class_id", "section"),
    )


class TeacherProfile(Base):
    __tablename__ = "teacher_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("tch"))
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    employee_id: Mapped[str] = mapped_column(String(30), nullable=False, default="FAC-101")
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    designation: Mapped[str] = mapped_column(String(120), nullable=False, default="Faculty Lecturer")
    department: Mapped[str] = mapped_column(String(120), nullable=False, default="General Academics")
    qualification: Mapped[str] = mapped_column(String(120), nullable=False, default="M.Sc., B.Ed.")
    phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    office_location: Mapped[str] = mapped_column(String(120), nullable=False, default="Faculty Block")
    office_hours: Mapped[str] = mapped_column(String(120), nullable=False, default="Mon-Fri 02:00 PM - 04:00 PM")
    bio: Mapped[str] = mapped_column(Text, nullable=False, default="")
    photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_classes_json: Mapped[list] = mapped_column(JSON, default=list)
    assigned_subjects_json: Mapped[list] = mapped_column(JSON, default=list)
    is_mentor: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")  # "ACTIVE" | "PENDING" | "INACTIVE"
    approval_status: Mapped[str] = mapped_column(String(20), default="PENDING")  # "PENDING" | "APPROVED" | "REMOVED"
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="teacher_profile")
