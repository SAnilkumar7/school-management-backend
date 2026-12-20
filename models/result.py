import uuid
from datetime import datetime
from sqlalchemy import String, Integer, Float, Boolean, ForeignKey, Index, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from models.base import Base


def gen_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


class ResultBatch(Base):
    __tablename__ = "result_batches"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("batch"))
    academic_year: Mapped[str] = mapped_column(String(20), default="2025-2026")
    class_id: Mapped[str] = mapped_column(String(64), ForeignKey("classes.id"), nullable=False)
    class_name: Mapped[str] = mapped_column(String(50), default="")
    section: Mapped[str] = mapped_column(String(5), nullable=False)
    exam_id: Mapped[str] = mapped_column(String(64), ForeignKey("exams.id"), nullable=False)
    exam_name: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")  # "DRAFT" | "PUBLISHED" | "UNPUBLISHED"
    version: Mapped[int] = mapped_column(Integer, default=1)
    total_students: Mapped[int] = mapped_column(Integer, default=0)
    passed_students: Mapped[int] = mapped_column(Integer, default=0)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    published_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class StudentResult(Base):
    __tablename__ = "results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("res"))
    student_id: Mapped[str] = mapped_column(String(64), ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False)
    student_name: Mapped[str] = mapped_column(String(120), default="")
    roll_number: Mapped[int] = mapped_column(Integer, default=0)
    class_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    section: Mapped[str] = mapped_column(String(5), nullable=False, default="A")
    exam_id: Mapped[str] = mapped_column(String(64), ForeignKey("exams.id"), nullable=False)
    subject_id: Mapped[str] = mapped_column(String(64), ForeignKey("subjects.id"), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(100), default="")
    max_marks: Mapped[int] = mapped_column(Integer, default=100)
    marks_obtained: Mapped[float] = mapped_column(Float, nullable=False)
    grade: Mapped[str] = mapped_column(String(5), nullable=False)
    remarks: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_pass: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    student = relationship("StudentProfile", back_populates="results")

    __table_args__ = (
        Index("idx_result_student", "student_id"),
        Index("idx_result_exam", "exam_id"),
    )
