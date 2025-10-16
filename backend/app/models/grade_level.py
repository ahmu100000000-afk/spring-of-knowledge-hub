from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional

class GradeLevelBase(BaseModel):
    grade: str
    max_capacity: int = 30
    current_enrollment: int = 0

class GradeLevelCreate(GradeLevelBase):
    branch_id: Optional[str] = None  # Optional for superadmin users

class GradeLevel(GradeLevelBase):
    id: str
    branch_id: Optional[str] = None  # Include branch_id in the response model
    academic_year: Optional[str] = None  # Add academic_year field
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True
