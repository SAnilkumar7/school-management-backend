from datetime import datetime
from typing import Literal, Optional, List
from pydantic import BaseModel, EmailStr, Field


class RegisterInitiateRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, description="Minimum 10 characters required")
    role: Literal["STUDENT", "TEACHER"] = "STUDENT"
    full_name: str = Field(default="", max_length=120)
    # Student optional fields
    class_id: Optional[str] = "cls_10"
    section: Optional[str] = "A"
    # Teacher optional fields
    department: Optional[str] = "General Academics"
    designation: Optional[str] = "Faculty Lecturer"
    qualification: Optional[str] = "M.Sc., B.Ed."
    phone: Optional[str] = ""
    assigned_classes: Optional[List[str]] = None
    assigned_subjects: Optional[List[str]] = None


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    otp_code: str = Field(min_length=6, max_length=6)


class ResendOtpRequest(BaseModel):
    email: EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AdminBootstrapRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, description="Minimum 12 characters for SuperAdmin")


class DemoLoginRequest(BaseModel):
    role: Literal["STUDENT", "TEACHER"] = "STUDENT"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 7200
    role: str
    email: str


class UserResponse(BaseModel):
    id: str
    email: str
    role: str
    is_active: bool
    approval_status: str = "APPROVED"
    created_at: datetime

    class Config:
        from_attributes = True
