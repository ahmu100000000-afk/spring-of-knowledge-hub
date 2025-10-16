"""
Student Password Models

Pydantic models for student password change operations
"""

from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any
from datetime import datetime


class PasswordChangeRequest(BaseModel):
    """Model for password change request"""
    current_password: str = Field(..., min_length=1, description="Current password")
    new_password: str = Field(..., min_length=8, description="New password")
    confirm_password: str = Field(..., min_length=8, description="Confirm new password")

    @validator('confirm_password')
    def passwords_match(cls, v, values):
        """Validate that new password and confirmation match"""
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('Passwords do not match')
        return v

    @validator('new_password')
    def different_from_current(cls, v, values):
        """Validate that new password is different from current"""
        if 'current_password' in values and v == values['current_password']:
            raise ValueError('New password must be different from current password')
        return v

    class Config:
        schema_extra = {
            "example": {
                "current_password": "oldpassword123",
                "new_password": "NewSecurePassword456!",
                "confirm_password": "NewSecurePassword456!"
            }
        }


class PasswordStrengthInfo(BaseModel):
    """Model for password strength information"""
    score: int = Field(..., ge=0, le=100, description="Password strength score (0-100)")
    requirements_met: List[str] = Field(default_factory=list, description="List of requirements that are met")
    missing_requirements: List[str] = Field(default_factory=list, description="List of missing requirements")

    class Config:
        schema_extra = {
            "example": {
                "score": 85,
                "requirements_met": [
                    "minimum_length",
                    "uppercase_letter",
                    "lowercase_letter",
                    "digit",
                    "special_character",
                    "entropy_threshold",
                    "no_common_patterns"
                ],
                "missing_requirements": []
            }
        }


class PasswordChangeResponse(BaseModel):
    """Model for password change response"""
    success: bool = Field(..., description="Whether the password change was successful")
    message: str = Field(..., description="Response message")
    password_strength: Optional[PasswordStrengthInfo] = Field(None, description="Password strength information")
    timestamp: datetime = Field(..., description="Timestamp of the password change")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Password changed successfully",
                "password_strength": {
                    "score": 85,
                    "requirements_met": [
                        "minimum_length",
                        "uppercase_letter",
                        "lowercase_letter",
                        "digit",
                        "special_character",
                        "entropy_threshold",
                        "no_common_patterns"
                    ],
                    "missing_requirements": []
                },
                "timestamp": "2024-01-15T10:30:00Z"
            }
        }


class PasswordValidationError(BaseModel):
    """Model for password validation error response"""
    success: bool = Field(False, description="Always false for validation errors")
    message: str = Field(..., description="Error message")
    errors: List[str] = Field(..., description="List of validation errors")

    class Config:
        schema_extra = {
            "example": {
                "success": False,
                "message": "Password validation failed",
                "errors": [
                    "Password must contain at least one uppercase letter",
                    "Password must contain at least one special character",
                    "Password entropy too low: 45.2 (minimum: 50.0)"
                ]
            }
        }


class PasswordChangeHistory(BaseModel):
    """Model for password change history entry"""
    event_type: str = Field(..., description="Type of event")
    ip_address: str = Field(..., description="IP address of the request")
    success: bool = Field(..., description="Whether the attempt was successful")
    error_message: Optional[str] = Field(None, description="Error message if failed")
    timestamp: datetime = Field(..., description="Timestamp of the event")
    created_at: datetime = Field(..., description="Record creation timestamp")

    class Config:
        schema_extra = {
            "example": {
                "event_type": "password_change",
                "ip_address": "192.168.1.100",
                "success": True,
                "error_message": None,
                "timestamp": "2024-01-15T10:30:00Z",
                "created_at": "2024-01-15T10:30:00Z"
            }
        }


class PasswordChangeHistoryResponse(BaseModel):
    """Model for password change history response"""
    student_id: str = Field(..., description="Student identifier")
    password_changes: List[PasswordChangeHistory] = Field(..., description="List of password change events")
    total_count: int = Field(..., description="Total number of password change events")
    limit: int = Field(..., description="Maximum number of events returned")
    offset: int = Field(..., description="Number of events skipped")

    class Config:
        schema_extra = {
            "example": {
                "student_id": "STU2024001",
                "password_changes": [
                    {
                        "event_type": "password_change",
                        "ip_address": "192.168.1.100",
                        "success": True,
                        "error_message": None,
                        "timestamp": "2024-01-15T10:30:00Z",
                        "created_at": "2024-01-15T10:30:00Z"
                    }
                ],
                "total_count": 3,
                "limit": 10,
                "offset": 0
            }
        }


class AdminPasswordResetRequest(BaseModel):
    """Model for admin password reset request"""
    student_id: str = Field(..., description="Student identifier")
    new_password: str = Field(..., min_length=8, description="New password to set")
    confirm_password: str = Field(..., min_length=8, description="Confirm new password")
    reset_reason: Optional[str] = Field(None, description="Reason for password reset")

    @validator('confirm_password')
    def passwords_match(cls, v, values):
        """Validate that password and confirmation match"""
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('Passwords do not match')
        return v

    class Config:
        schema_extra = {
            "example": {
                "student_id": "STU2024001",
                "new_password": "TempSecurePassword789!",
                "confirm_password": "TempSecurePassword789!",
                "reset_reason": "Student forgot password"
            }
        }


class AdminPasswordResetResponse(BaseModel):
    """Model for admin password reset response"""
    success: bool = Field(..., description="Whether the reset was successful")
    message: str = Field(..., description="Response message")
    password_strength: PasswordStrengthInfo = Field(..., description="Password strength information")
    reset_by: str = Field(..., description="ID of admin who performed the reset")
    timestamp: datetime = Field(..., description="Timestamp of the reset")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Student password reset successfully",
                "password_strength": {
                    "score": 90,
                    "requirements_met": [
                        "minimum_length",
                        "uppercase_letter",
                        "lowercase_letter",
                        "digit",
                        "special_character",
                        "entropy_threshold",
                        "no_common_patterns"
                    ],
                    "missing_requirements": []
                },
                "reset_by": "admin_123",
                "timestamp": "2024-01-15T10:30:00Z"
            }
        }


class TemporaryPasswordResponse(BaseModel):
    """Model for temporary password generation response"""
    success: bool = Field(..., description="Whether the temporary password was generated")
    message: str = Field(..., description="Response message")
    temporary_password: str = Field(..., description="Generated temporary password")
    student_id: str = Field(..., description="Student identifier")
    expires_at: datetime = Field(..., description="Password expiration time")
    timestamp: datetime = Field(..., description="Generation timestamp")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Temporary password generated successfully",
                "temporary_password": "xK9#mP2$qR5@nT8!",
                "student_id": "STU2024001",
                "expires_at": "2024-01-16T10:30:00Z",
                "timestamp": "2024-01-15T10:30:00Z"
            }
        }


class PasswordValidationRequest(BaseModel):
    """Model for password validation request"""
    password: str = Field(..., min_length=1, description="Password to validate")
    check_strength: bool = Field(default=True, description="Whether to calculate password strength")

    class Config:
        schema_extra = {
            "example": {
                "password": "TestPassword123!",
                "check_strength": True
            }
        }


class PasswordValidationResponse(BaseModel):
    """Model for password validation response"""
    is_valid: bool = Field(..., description="Whether the password meets requirements")
    strength_score: Optional[int] = Field(None, description="Password strength score (0-100)")
    requirements_met: List[str] = Field(default_factory=list, description="Met requirements")
    missing_requirements: List[str] = Field(default_factory=list, description="Missing requirements")
    entropy: Optional[float] = Field(None, description="Password entropy score")
    detected_patterns: List[str] = Field(default_factory=list, description="Detected weak patterns")

    class Config:
        schema_extra = {
            "example": {
                "is_valid": True,
                "strength_score": 75,
                "requirements_met": [
                    "minimum_length",
                    "uppercase_letter",
                    "lowercase_letter",
                    "digit",
                    "special_character"
                ],
                "missing_requirements": ["entropy_threshold"],
                "entropy": 48.5,
                "detected_patterns": []
            }
        }