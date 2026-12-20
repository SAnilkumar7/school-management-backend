import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, Text, Integer
from sqlalchemy.orm import Mapped, mapped_column
from models.base import Base


def gen_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


class SchoolActivity(Base):
    __tablename__ = "activities"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("act"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    date: Mapped[str] = mapped_column(String(20), nullable=False)
    summary: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    image_url: Mapped[str] = mapped_column(String(500), nullable=False)
    featured: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SchoolEvent(Base):
    __tablename__ = "events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("evt"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    start_date: Mapped[str] = mapped_column(String(20), nullable=False)
    end_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    location: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    target_audience: Mapped[str] = mapped_column(String(20), default="ALL")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class HeroSlide(Base):
    __tablename__ = "hero_slides"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("slide"))
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    subtitle: Mapped[str] = mapped_column(String(400), nullable=False)
    badge: Mapped[str | None] = mapped_column(String(100), nullable=True)
    image_url: Mapped[str] = mapped_column(String(600), nullable=False)
    cta_text: Mapped[str | None] = mapped_column(String(100), nullable=True)
    cta_action: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    display_order: Mapped[int] = mapped_column(Integer, default=1)


class StudentStory(Base):
    __tablename__ = "student_stories"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("story"))
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    batch_year: Mapped[str] = mapped_column(String(50), nullable=False)
    current_achievement: Mapped[str] = mapped_column(String(255), nullable=False)
    testimonial: Mapped[str] = mapped_column(Text, nullable=False)
    photo_url: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[str] = mapped_column(String(30), default="ACADEMIC")


class SchoolAnnouncement(Base):
    __tablename__ = "announcements"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: gen_id("ann"))
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    target_class: Mapped[str] = mapped_column(String(64), default="ALL")
    priority: Mapped[str] = mapped_column(String(20), default="NORMAL")
    category: Mapped[str] = mapped_column(String(40), default="ACADEMIC")
    date: Mapped[str] = mapped_column(String(20), nullable=False)
    author: Mapped[str] = mapped_column(String(120), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    attachment_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
