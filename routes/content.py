from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from core.database import get_async_db
from core.deps import get_current_user, require_admin, require_staff
from models.user import User
from models.content import SchoolActivity, SchoolEvent, HeroSlide, SchoolAnnouncement
from models.audit import AuditLog
from schemas.lms import AnnouncementCreate, AnnouncementUpdate
from services.serializers import (
    serialize_activity,
    serialize_event,
    serialize_slide,
    serialize_announcement,
)

router = APIRouter()


class ActivityPayload(BaseModel):
    title: str
    category: str
    date: str
    summary: str
    description: str
    image_url: str
    featured: bool = False


class ActivityUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    date: Optional[str] = None
    summary: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    featured: Optional[bool] = None


class EventPayload(BaseModel):
    title: str
    category: str
    start_date: str
    end_date: Optional[str] = None
    location: str
    description: str
    target_audience: str = "ALL"


class EventUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    target_audience: Optional[str] = None


class HeroSlidePayload(BaseModel):
    title: str
    subtitle: str
    badge: Optional[str] = None
    image_url: str
    cta_text: Optional[str] = None
    cta_action: Optional[str] = "admissions"
    is_active: bool = True
    display_order: int = 1


class HeroSlideUpdate(BaseModel):
    title: Optional[str] = None
    subtitle: Optional[str] = None
    badge: Optional[str] = None
    image_url: Optional[str] = None
    cta_text: Optional[str] = None
    cta_action: Optional[str] = None
    is_active: Optional[bool] = None
    display_order: Optional[int] = None


# ACTIVITIES
@router.get("/activities")
async def list_activities(db: Annotated[AsyncSession, Depends(get_async_db)]):
    res = await db.execute(select(SchoolActivity).order_by(SchoolActivity.date.desc()))
    return [serialize_activity(a) for a in res.scalars().all()]


@router.post("/activities", status_code=status.HTTP_201_CREATED)
async def create_activity(
    payload: ActivityPayload,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    obj = SchoolActivity(**payload.model_dump())
    db.add(obj)
    db.add(AuditLog(admin_id=admin.id, admin_email=admin.email, action="CREATE_ACTIVITY", target_entity="SchoolActivity", target_id="new", changes_summary=f"Published activity: {payload.title}", ip_address="127.0.0.1"))
    await db.commit()
    await db.refresh(obj)
    return serialize_activity(obj)


@router.patch("/activities/{activity_id}")
async def update_activity(
    activity_id: str,
    payload: ActivityUpdate,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(SchoolActivity).where(SchoolActivity.id == activity_id))
    obj = res.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Activity not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return serialize_activity(obj)


@router.delete("/activities/{activity_id}")
async def delete_activity(
    activity_id: str,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    await db.execute(delete(SchoolActivity).where(SchoolActivity.id == activity_id))
    await db.commit()
    return {"message": "Activity deleted."}


# EVENTS (Authenticated read only, Staff/Admin CRUD)
@router.get("/events")
async def list_events(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(SchoolEvent).order_by(SchoolEvent.start_date))
    return [serialize_event(e) for e in res.scalars().all()]


@router.post("/events", status_code=status.HTTP_201_CREATED)
async def create_event(
    payload: EventPayload,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    obj = SchoolEvent(**payload.model_dump())
    db.add(obj)
    db.add(AuditLog(admin_id=staff.id, admin_email=staff.email, action="CREATE_EVENT", target_entity="SchoolEvent", target_id="new", changes_summary=f"Scheduled event: {payload.title}", ip_address="127.0.0.1"))
    await db.commit()
    await db.refresh(obj)
    return serialize_event(obj)


@router.patch("/events/{event_id}")
async def update_event(
    event_id: str,
    payload: EventUpdate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(SchoolEvent).where(SchoolEvent.id == event_id))
    obj = res.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Event not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return serialize_event(obj)


@router.delete("/events/{event_id}")
async def delete_event(
    event_id: str,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    await db.execute(delete(SchoolEvent).where(SchoolEvent.id == event_id))
    await db.commit()
    return {"message": "Event deleted."}


# HERO SLIDES
@router.get("/hero-slides")
async def list_hero_slides(db: Annotated[AsyncSession, Depends(get_async_db)]):
    res = await db.execute(select(HeroSlide).order_by(HeroSlide.display_order))
    return [serialize_slide(s) for s in res.scalars().all()]


@router.post("/hero-slides", status_code=status.HTTP_201_CREATED)
async def create_hero_slide(
    payload: HeroSlidePayload,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    obj = HeroSlide(**payload.model_dump())
    db.add(obj)
    db.add(AuditLog(admin_id=admin.id, admin_email=admin.email, action="ADD_HERO_SLIDE", target_entity="HeroSlide", target_id="new", changes_summary=f"Created hero banner slide: {payload.title}", ip_address="127.0.0.1"))
    await db.commit()
    await db.refresh(obj)
    return serialize_slide(obj)


@router.patch("/hero-slides/{slide_id}")
async def update_hero_slide(
    slide_id: str,
    payload: HeroSlideUpdate,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(HeroSlide).where(HeroSlide.id == slide_id))
    obj = res.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Slide not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return serialize_slide(obj)


@router.delete("/hero-slides/{slide_id}")
async def delete_hero_slide(
    slide_id: str,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    await db.execute(delete(HeroSlide).where(HeroSlide.id == slide_id))
    await db.commit()
    return {"message": "Slide deleted."}


# ANNOUNCEMENTS
@router.get("/announcements")
async def list_announcements(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(SchoolAnnouncement).order_by(SchoolAnnouncement.date.desc()))
    return [serialize_announcement(a) for a in res.scalars().all()]


@router.post("/announcements", status_code=status.HTTP_201_CREATED)
async def create_announcement(
    payload: AnnouncementCreate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    obj = SchoolAnnouncement(**payload.model_dump())
    db.add(obj)
    db.add(AuditLog(admin_id=staff.id, admin_email=staff.email, action="PUBLISH_ANNOUNCEMENT", target_entity="SchoolAnnouncement", target_id="new", changes_summary=f"Published circular: {payload.title}", ip_address="127.0.0.1"))
    await db.commit()
    await db.refresh(obj)
    return serialize_announcement(obj)


@router.patch("/announcements/{ann_id}")
async def update_announcement(
    ann_id: str,
    payload: AnnouncementUpdate,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    res = await db.execute(select(SchoolAnnouncement).where(SchoolAnnouncement.id == ann_id))
    obj = res.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Announcement not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return serialize_announcement(obj)


@router.delete("/announcements/{ann_id}")
async def delete_announcement(
    ann_id: str,
    staff: Annotated[User, Depends(require_staff)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
):
    await db.execute(delete(SchoolAnnouncement).where(SchoolAnnouncement.id == ann_id))
    await db.commit()
    return {"message": "Announcement deleted."}
