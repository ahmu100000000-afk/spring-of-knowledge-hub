from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional
from datetime import datetime

class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    role: str = Field(default="student")
    phone: Optional[str] = None
    branch_id: Optional[str] = None

    # Student-specific authentication fields
    is_student: bool = Field(default=False, description="Distinguish student accounts from regular users")
    student_id: Optional[str] = Field(None, description="Link to student record for student accounts")
    auth_method: str = Field(default="email", description="Authentication method used (email, student_id, etc.)")

    @validator('auth_method')
    def validate_auth_method(cls, v):
        allowed_methods = ['email', 'student_id', 'google', 'microsoft']
        if v not in allowed_methods:
            raise ValueError(f'Auth method must be one of: {allowed_methods}')
        return v

class UserCreate(UserBase):
    password: str = Field(..., min_length=12, description="Password must be at least 12 characters")

class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    role: Optional[str] = None
    phone: Optional[str] = None
    branch_id: Optional[str] = None
    password: Optional[str] = Field(None, min_length=12, description="Password must be at least 12 characters")

    # Student-specific authentication fields
    is_student: Optional[bool] = Field(None, description="Distinguish student accounts from regular users")
    student_id: Optional[str] = Field(None, description="Link to student record for student accounts")
    auth_method: Optional[str] = Field(None, description="Authentication method used (email, student_id, etc.)")

class User(UserBase):
    id: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        orm_mode = True
