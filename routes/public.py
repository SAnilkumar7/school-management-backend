from typing import Annotated
from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_async_db
from models.academic import ClassRoom, Subject, ExamTerm
from models.content import SchoolActivity, HeroSlide, StudentStory
from services.export_service import build_project_zip_bytes
from services.serializers import (
    serialize_class,
    serialize_subject,
    serialize_exam,
    serialize_activity,
    serialize_slide,
    serialize_story,
)

router = APIRouter()


@router.get("/bootstrap")
async def get_public_bootstrap(db: Annotated[AsyncSession, Depends(get_async_db)]):
    """Public visitor catalog: classes, subjects, exams, hero slides, activities, student stories."""
    cls_res = await db.execute(select(ClassRoom).order_by(ClassRoom.numeric_grade))
    sub_res = await db.execute(select(Subject))
    exm_res = await db.execute(select(ExamTerm))
    slide_res = await db.execute(select(HeroSlide).order_by(HeroSlide.display_order))
    act_res = await db.execute(select(SchoolActivity).order_by(SchoolActivity.date.desc()))
    story_res = await db.execute(select(StudentStory))

    return {
        "classes": [serialize_class(c) for c in cls_res.scalars().all()],
        "subjects": [serialize_subject(s) for s in sub_res.scalars().all()],
        "exams": [serialize_exam(e) for e in exm_res.scalars().all()],
        "hero_slides": [serialize_slide(s) for s in slide_res.scalars().all()],
        "activities": [serialize_activity(a) for a in act_res.scalars().all()],
        "student_stories": [serialize_story(st) for st in story_res.scalars().all()],
    }


@router.get("/export-project.zip")
async def export_project_zip():
    """Downloads the clean separated frontend/ + backend/ full-stack source archive."""
    zip_bytes = build_project_zip_bytes()
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="academiapro-fullstack.zip"',
            "Cache-Control": "no-store",
        },
    )
