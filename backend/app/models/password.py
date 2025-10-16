"""
Password validation and security models for comprehensive password management.
"""

from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime
import re


class PasswordStrengthLevel(str, Enum):
    """Password strength levels."""
    WEAK = "weak"
    FAIR = "fair"
    GOOD = "good"
    STRONG = "strong"


class PasswordRequirement(BaseModel):
    """Individual password requirement status."""
    name: str = Field(..., description="Name of the requirement")
    met: bool = Field(..., description="Whether the requirement is met")
    description: str = Field(..., description="Human-readable description")
    regex_pattern: Optional[str] = Field(None, description="Regex pattern for validation")
    min_value: Optional[int] = Field(None, description="Minimum value required")
    current_value: Optional[int] = Field(None, description="Current value achieved")
    error_message: Optional[str] = Field(None, description="Error message if not met")


class PasswordStrength(BaseModel):
    """Password strength assessment metrics."""
    score: int = Field(..., ge=0, le=100, description="Strength score 0-100")
    level: PasswordStrengthLevel = Field(..., description="Strength level category")
    entropy: float = Field(..., ge=0, description="Shannon entropy in bits")
    crack_time_seconds: Optional[int] = Field(None, description="Estimated crack time in seconds")
    requirements_met: List[str] = Field(default_factory=list, description="List of met requirements")
    missing_requirements: List[str] = Field(default_factory=list, description="List of missing requirements")
    suggestions: List[str] = Field(default_factory=list, description="Improvement suggestions")


class PasswordValidationResult(BaseModel):
    """Complete password validation outcome."""
    is_valid: bool = Field(..., description="Overall validation status")
    score: int = Field(..., ge=0, le=100, description="Overall score 0-100")
    strength: PasswordStrength = Field(..., description="Strength assessment")
    requirements: List[PasswordRequirement] = Field(..., description="All requirement checks")
    errors: List[str] = Field(default_factory=list, description="Validation error messages")
    warnings: List[str] = Field(default_factory=list, description="Warning messages")
    suggestions: List[str] = Field(default_factory=list, description="Improvement suggestions")

    @validator('requirements')
    def validate_requirements(cls, v):
        """Ensure at least one requirement is checked."""
        if not v:
            raise ValueError("At least one requirement must be checked")
        return v


class PasswordChangeRequest(BaseModel):
    """Password change request validation."""
    current_password: Optional[str] = Field(None, description="Current password for verification")
    new_password: str = Field(..., min_length=1, description="New password")
    confirm_password: str = Field(..., min_length=1, description="Password confirmation")
    student_id: Optional[str] = Field(None, description="Student ID for context")

    @validator('confirm_password')
    def passwords_match(cls, v, values):
        """Ensure new password and confirmation match."""
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('Passwords do not match')
        return v

    @validator('new_password')
    def validate_new_password_complexity(cls, v):
        """Basic client-side validation before server validation."""
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        return v


class PasswordHistoryEntry(BaseModel):
    """Password history record for preventing reuse."""
    id: Optional[str] = Field(None, description="Unique identifier")
    student_id: str = Field(..., description="Student ID")
    password_hash: str = Field(..., description="Hashed password")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="When password was set")
    password_strength: Optional[PasswordStrength] = Field(None, description="Password strength at creation")
    is_default_password: bool = Field(default=False, description="Whether this was a default password")
    change_reason: Optional[str] = Field(None, description="Reason for password change")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class PasswordPolicyConfig(BaseModel):
    """Configuration for password policy requirements."""
    min_length: int = Field(default=12, ge=8, le=128, description="Minimum password length")
    max_length: int = Field(default=128, ge=8, le=1024, description="Maximum password length")
    require_uppercase: bool = Field(default=True, description="Require uppercase letters")
    require_lowercase: bool = Field(default=True, description="Require lowercase letters")
    require_digits: bool = Field(default=True, description="Require digits")
    require_special_chars: bool = Field(default=True, description="Require special characters")
    min_entropy: float = Field(default=50.0, ge=0, description="Minimum entropy in bits")
    prevent_common_passwords: bool = Field(default=True, description="Prevent common passwords")
    prevent_repeated_patterns: bool = Field(default=True, description="Prevent repeated patterns")
    prevent_keyboard_patterns: bool = Field(default=True, description="Prevent keyboard sequences")
    prevent_default_passwords: bool = Field(default=True, description="Prevent default passwords")
    password_history_count: int = Field(default=5, ge=0, le=50, description="Number of passwords to remember")
    prevent_password_reuse: bool = Field(default=True, description="Prevent password reuse")

    # Special character sets
    special_chars: str = Field(
        default="!@#$%^&*()_+-=[]{}|;:,.<>?",
        description="Allowed special characters"
    )

    # Common password settings
    common_password_threshold: int = Field(
        default=10000,
        ge=100,
        description="Number of common passwords to check against"
    )

    # Pattern detection settings
    max_repeated_chars: int = Field(
        default=2,
        ge=1,
        description="Maximum repeated characters allowed"
    )
    max_sequence_length: int = Field(
        default=3,
        ge=2,
        description="Maximum sequence length allowed"
    )


class PasswordResetRequest(BaseModel):
    """Password reset request model."""
    student_id: str = Field(..., description="Student ID requesting reset")
    reset_token: Optional[str] = Field(None, description="Reset token if using token-based reset")
    new_password: str = Field(..., min_length=1, description="New password")
    confirm_password: str = Field(..., min_length=1, description="Password confirmation")

    @validator('confirm_password')
    def passwords_match(cls, v, values):
        """Ensure passwords match."""
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('Passwords do not match')
        return v


class PasswordSecurityEvent(BaseModel):
    """Security event related to password operations."""
    id: Optional[str] = Field(None, description="Unique event identifier")
    student_id: str = Field(..., description="Student ID")
    event_type: str = Field(..., description="Type of security event")
    event_description: str = Field(..., description="Event description")
    ip_address: Optional[str] = Field(None, description="IP address of request")
    user_agent: Optional[str] = Field(None, description="User agent string")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")
    success: bool = Field(..., description="Whether the operation was successful")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional event details")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class PasswordAnalysisResult(BaseModel):
    """Detailed password analysis for debugging and monitoring."""
    password_hash: str = Field(..., description="Hash of the analyzed password")
    analysis_timestamp: datetime = Field(default_factory=datetime.utcnow, description="When analysis was performed")
    validation_result: PasswordValidationResult = Field(..., description="Full validation result")
    analysis_details: Dict[str, Any] = Field(default_factory=dict, description="Detailed analysis metrics")
    processing_time_ms: Optional[float] = Field(None, description="Time taken to analyze password")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class DefaultPasswordPattern(BaseModel):
    """Pattern for detecting default student passwords."""
    pattern: str = Field(..., description="Regex pattern for default password")
    description: str = Field(..., description="Pattern description")
    example: str = Field(..., description="Example of the pattern")
    is_active: bool = Field(default=True, description="Whether pattern is currently active")

    @validator('pattern')
    def validate_regex_pattern(cls, v):
        """Ensure the pattern is a valid regex."""
        try:
            re.compile(v)
        except re.error as e:
            raise ValueError(f"Invalid regex pattern: {e}")
        return v


class PasswordPolicy(BaseModel):
    """Complete password policy configuration."""
    id: Optional[str] = Field(None, description="Policy identifier")
    name: str = Field(..., description="Policy name")
    description: Optional[str] = Field(None, description="Policy description")
    config: PasswordPolicyConfig = Field(..., description="Policy configuration")
    is_active: bool = Field(default=True, description="Whether policy is active")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    version: int = Field(default=1, ge=1, description="Policy version")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


# Common password lists (simplified version - in production, use comprehensive lists)
COMMON_PASSWORDS = [
    "password", "123456", "password123", "admin", "qwerty", "letmein",
    "welcome", "monkey", "1234567890", "password1", "123123", "dragon",
    "master", "hello", "freedom", "whatever", "qazwsx", "trustno1",
    "123qwe", "1q2w3e4r", "zxcvbnm", "123abc", "password1234"
]

# Keyboard patterns to detect
KEYBOARD_PATTERNS = [
    "qwerty", "asdf", "zxcv", "qwertyuiop", "asdfghjkl", "zxcvbnm",
    "123456", "234567", "345678", "456789", "567890", "012345",
    "qwertyuiop", "asdfghjkl", "zxcvbnm", "qazwsx", "1qaz", "2wsx"
]

# Default password patterns for students
DEFAULT_PASSWORD_PATTERNS = [
    DefaultPasswordPattern(
        pattern=r"^[a-zA-Z]+\.[a-zA-Z]+321$",
        description="Student default password format: firstname.grandfathername321",
        example="john.doe321"
    ),
    DefaultPasswordPattern(
        pattern=r"^[a-zA-Z]+\.[a-zA-Z]+123$",
        description="Alternative default password format: firstname.grandfathername123",
        example="john.doe123"
    )
]