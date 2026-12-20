from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class SingleResultEntry(BaseModel):
    id: str
    student_id: str
    student_name: str
    roll_number: int
    class_id: str
    section: str
    subject_id: str
    subject_name: str
    max_marks: int
    marks_obtained: float
    grade: str
    is_pass: bool
    remarks: Optional[str] = None


class ParsedRowInput(BaseModel):
    row_index: int
    roll_number: Optional[int]
    student_name: str
    marks: Dict[str, Optional[float]]
    errors: List[str] = Field(default_factory=list)
    is_valid: bool = True


class SaveDraftBatchRequest(BaseModel):
    class_id: str
    section: str
    exam_id: str
    parsed_rows: List[ParsedRowInput]


class ManualStudentResultRequest(BaseModel):
    student_id: str
    exam_id: str = "exam_term1"
    marks: Dict[str, float]


class PublishBatchRequest(BaseModel):
    batch_id: str
    confirm_reviewed: bool = Field(default=False)


class ResultBatchResponse(BaseModel):
    id: str
    academic_year: str
    class_id: str
    class_name: str
    section: str
    exam_id: str
    exam_name: str
    status: str
    version: int
    total_students: int
    passed_students: int
    published_at: Optional[datetime] = None
    published_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
