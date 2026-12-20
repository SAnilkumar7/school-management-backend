from fastapi import APIRouter
from routes import auth, public, students, admin, results, analytics, content, lms

api_router = APIRouter()

api_router.include_router(public.router, prefix="/public", tags=["Public Catalog"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication & Security"])
api_router.include_router(students.router, prefix="/students", tags=["Student Self-Service Portal"])
api_router.include_router(admin.router, prefix="/admin", tags=["Admin Roster & Faculty Control"])
api_router.include_router(results.router, prefix="/results", tags=["Results Excel Validation & Publishing"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Analytics & At-Risk Statistical Engine"])
api_router.include_router(content.router, prefix="/content", tags=["Activities, Events, Slides & Announcements"])
api_router.include_router(lms.router, prefix="/lms", tags=["Courses, Timetables, Attendance, Assignments & Mentors"])
