from pydantic import BaseModel, Field, EmailStr, validator
from typing import Optional
from datetime import date, datetime
from .school_class import SchoolClass
import re

class StudentBase(BaseModel):
    student_id: str = Field(..., description="Unique student identifier")
    first_name: str
    last_name: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = Field(None, description="Male, Female, M, F")
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = Field(None, description="Student email for authentication")
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    medical_info: Optional[str] = None
    previous_school: Optional[str] = None
    grade_level: str
    class_id: Optional[str] = None
    admission_date: Optional[date] = None
    parent_guardian_id: Optional[str] = None
    father_name: Optional[str] = None
    grandfather_name: Optional[str] = None
    mother_name: Optional[str] = None
    photo_url: Optional[str] = None
    current_class: Optional[str] = None
    current_section: Optional[str] = None
    status: Optional[str] = Field(default="Active")
    phone_secondary: Optional[str] = None
    birth_certificate_url: Optional[str] = None
    id_card: Optional[str] = None
    previous_report_card: Optional[str] = None
    immunization_record: Optional[str] = None
    health_policy: Optional[str] = None
    other_document: Optional[str] = None
    branch_id: Optional[str] = None

    # Authentication fields for student login
    password_hash: Optional[str] = Field(None, description="Hashed password for authentication")
    password_changed: bool = Field(default=False, description="Track if default password was changed")
    password_last_changed_at: Optional[datetime] = Field(None, description="Last password change timestamp")
    account_locked: bool = Field(default=False, description="Account lockout status")
    account_locked_until: Optional[datetime] = Field(None, description="Lockout expiration time")
    failed_login_attempts: int = Field(default=0, description="Failed login attempt counter")
    last_login_at: Optional[datetime] = Field(None, description="Last successful login timestamp")
    login_method: str = Field(default="student_id", description="Authentication method (always 'student_id' for students)")

    @validator('login_method')
    def validate_login_method(cls, v):
        if v != 'student_id':
            raise ValueError('Student login method must be "student_id"')
        return v

class StudentCreate(StudentBase):
    pass

class Student(StudentBase):
    id: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    classes: Optional[SchoolClass] = None

    class Config:
        orm_mode = True

class StudentUpdate(BaseModel):
    student_id: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = Field(None, description="Student email for authentication")
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    medical_info: Optional[str] = None
    previous_school: Optional[str] = None
    grade_level: Optional[str] = None
    class_id: Optional[str] = None
    admission_date: Optional[date] = None
    parent_guardian_id: Optional[str] = None
    father_name: Optional[str] = None
    grandfather_name: Optional[str] = None
    mother_name: Optional[str] = None
    photo_url: Optional[str] = None
    current_class: Optional[str] = None
    current_section: Optional[str] = None
    status: Optional[str] = None
    phone_secondary: Optional[str] = None
    birth_certificate_url: Optional[str] = None
    id_card: Optional[str] = None
    previous_report_card: Optional[str] = None
    immunization_record: Optional[str] = None
    health_policy: Optional[str] = None
    other_document: Optional[str] = None
    branch_id: Optional[str] = None

    # Authentication fields for student login
    email: Optional[EmailStr] = Field(None, description="Student email for authentication")
    password_hash: Optional[str] = Field(None, description="Hashed password for authentication")
    password_changed: Optional[bool] = Field(None, description="Track if default password was changed")
    password_last_changed_at: Optional[datetime] = Field(None, description="Last password change timestamp")
    account_locked: Optional[bool] = Field(None, description="Account lockout status")
    account_locked_until: Optional[datetime] = Field(None, description="Lockout expiration time")
    failed_login_attempts: Optional[int] = Field(None, description="Failed login attempt counter")
    last_login_at: Optional[datetime] = Field(None, description="Last successful login timestamp")
    login_method: Optional[str] = Field(None, description="Authentication method (always 'student_id' for students)")

    class Config:
        orm_mode = True
