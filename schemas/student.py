from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class StudentProfileCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    class_id: str
    section: str = Field(min_length=1, max_length=5, default="A")
    date_of_birth: str
    gender: str
    guardian_name: str
    guardian_phone: str
    address: str
    photo_url: Optional[str] = None
    academic_year: Optional[str] = "2025-2026"


class StudentProfileUpdate(BaseModel):
    guardian_phone: Optional[str] = None
    address: Optional[str] = None
    photo_url: Optional[str] = None


class AdminStudentCreate(BaseModel):
    email: Optional[str] = None
    full_name: str = Field(min_length=2, max_length=120)
    class_id: str
    section: str = "A"
    date_of_birth: str = "2009-01-01"
    gender: str = "MALE"
    guardian_name: str = ""
    guardian_phone: str = ""
    address: str = ""
    photo_url: Optional[str] = None
    academic_year: str = "2025-2026"


class AdminStudentUpdate(BaseModel):
    full_name: Optional[str] = None
    class_id: Optional[str] = None
    section: Optional[str] = None
    roll_number: Optional[int] = None
    date_of_birth: Optional[str] = None
    gender: Optional[str] = None
    guardian_name: Optional[str] = None
    guardian_phone: Optional[str] = None
    address: Optional[str] = None
    photo_url: Optional[str] = None
    status: Optional[str] = None
    approval_status: Optional[str] = None


class StudentProfileResponse(BaseModel):
    id: str
    user_id: str
    email: str = ""
    full_name: str
    academic_year: str
    class_id: str
    class_name: str
    section: str
    roll_number: Optional[int]
    date_of_birth: str
    gender: str
    guardian_name: str
    guardian_phone: str
    address: str
    photo_url: Optional[str]
    is_profile_completed: bool
    status: str
    approval_status: str = "APPROVED"
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TeacherCreate(BaseModel):
    email: str
    password: Optional[str] = None
    full_name: str
    employee_id: Optional[str] = None
    designation: str = "Faculty Lecturer"
    department: str = "General Academics"
    qualification: str = "M.Sc., B.Ed."
    phone: str = ""
    office_location: str = "Faculty Block"
    office_hours: str = "Mon-Fri 02:00 PM - 04:00 PM"
    bio: str = ""
    photo_url: Optional[str] = None
    assigned_classes: List[str] = Field(default_factory=list)
    assigned_subjects: List[str] = Field(default_factory=list)
    is_mentor: bool = True


class TeacherUpdate(BaseModel):
    full_name: Optional[str] = None
    employee_id: Optional[str] = None
    designation: Optional[str] = None
    department: Optional[str] = None
    qualification: Optional[str] = None
    phone: Optional[str] = None
    office_location: Optional[str] = None
    office_hours: Optional[str] = None
    bio: Optional[str] = None
    photo_url: Optional[str] = None
    assigned_classes: Optional[List[str]] = None
    assigned_subjects: Optional[List[str]] = None
    is_mentor: Optional[bool] = None
    status: Optional[str] = None
    approval_status: Optional[str] = None
