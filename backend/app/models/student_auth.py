from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime
from enum import Enum


class StudentAuthEventType(str, Enum):
    """Authentication event types for student tracking"""
    LOGIN = "login"
    LOGOUT = "logout"
    PASSWORD_CHANGE = "password_change"
    ACCOUNT_LOCKED = "account_locked"
    ACCOUNT_UNLOCKED = "account_unlocked"
    FAILED_LOGIN = "failed_login"
    PASSWORD_RESET_REQUEST = "password_reset_request"
    PASSWORD_RESET_SUCCESS = "password_reset_success"


class StudentAuthBase(BaseModel):
    """Base model for student authentication events"""
    student_id: str = Field(..., description="Student identifier")
    event_type: StudentAuthEventType = Field(..., description="Type of authentication event")
    ip_address: str = Field(..., description="Source IP address of the event")
    user_agent: Optional[str] = Field(None, description="Browser/device information")
    success: bool = Field(..., description="Whether the event was successful")
    error_message: Optional[str] = Field(None, description="Error details if event failed")
    session_id: Optional[str] = Field(None, description="Session identifier for tracking")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")

    @validator('event_type')
    def validate_event_type_consistency(cls, v, values):
        """Validate that event type is consistent with success flag"""
        success = values.get('success', True)

        # Failed events should have specific types
        if not success and v in [StudentAuthEventType.LOGIN, StudentAuthEventType.LOGOUT]:
            raise ValueError("Failed authentication events should use FAILED_LOGIN type")

        # Account lock/unlock events should be successful by nature
        if v in [StudentAuthEventType.ACCOUNT_LOCKED, StudentAuthEventType.ACCOUNT_UNLOCKED]:
            if not success:
                raise ValueError("Account lock/unlock events should be marked as successful")

        return v

    @validator('error_message')
    def validate_error_message(cls, v, values):
        """Error message should be present for failed events"""
        success = values.get('success', True)
        if not success and not v:
            raise ValueError("Error message is required for failed authentication events")
        return v


class StudentAuthCreate(StudentAuthBase):
    """Model for creating new student authentication events"""
    pass


class StudentAuth(StudentAuthBase):
    """Complete student authentication event model with database fields"""
    id: str
    created_at: Optional[datetime] = Field(None, description="Record creation timestamp")

    class Config:
        from_attributes = True
        schema_extra = {
            "example": {
                "student_id": "STU2024001",
                "event_type": "login",
                "ip_address": "192.168.1.100",
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "success": True,
                "error_message": None,
                "session_id": "sess_abc123def456",
                "timestamp": "2024-01-15T10:30:00Z",
                "id": "auth_123456789",
                "created_at": "2024-01-15T10:30:00Z"
            }
        }


class StudentAuthQuery(BaseModel):
    """Model for querying student authentication logs"""
    student_id: Optional[str] = None
    event_type: Optional[StudentAuthEventType] = None
    success: Optional[bool] = None
    start_date: Optional[datetime] = Field(None, description="Start date for filtering events")
    end_date: Optional[datetime] = Field(None, description="End date for filtering events")
    ip_address: Optional[str] = None
    limit: int = Field(default=100, ge=1, le=1000, description="Maximum number of results to return")
    offset: int = Field(default=0, ge=0, description="Number of results to skip")

    @validator('end_date')
    def validate_date_range(cls, v, values):
        """Ensure end_date is after start_date"""
        start_date = values.get('start_date')
        if start_date and v and v <= start_date:
            raise ValueError("End date must be after start date")
        return v


class StudentAuthSummary(BaseModel):
    """Model for student authentication statistics and summaries"""
    student_id: str
    total_logins: int
    successful_logins: int
    failed_logins: int
    last_login: Optional[datetime] = None
    last_failed_login: Optional[datetime] = None
    account_lockouts: int
    password_changes: int
    unique_ip_addresses: int
    most_common_ip: Optional[str] = None
    login_success_rate: float = Field(..., description="Success rate as percentage (0-100)")

    @validator('login_success_rate')
    def calculate_success_rate(cls, v, values):
        """Ensure success rate is within valid range"""
        if not 0 <= v <= 100:
            raise ValueError("Success rate must be between 0 and 100")
        return v

    class Config:
        schema_extra = {
            "example": {
                "student_id": "STU2024001",
                "total_logins": 150,
                "successful_logins": 145,
                "failed_logins": 5,
                "last_login": "2024-01-15T10:30:00Z",
                "last_failed_login": "2024-01-14T15:45:00Z",
                "account_lockouts": 1,
                "password_changes": 2,
                "unique_ip_addresses": 3,
                "most_common_ip": "192.168.1.100",
                "login_success_rate": 96.67
            }
        }