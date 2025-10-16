# Import all model classes for easier access
from .student import Student, StudentBase, StudentCreate, StudentUpdate
from .user import User, UserBase, UserCreate, UserUpdate
from .student_auth import (
    StudentAuth,
    StudentAuthBase,
    StudentAuthCreate,
    StudentAuthEventType,
    StudentAuthQuery,
    StudentAuthSummary
)
from .password import (
    PasswordRequirement,
    PasswordStrength,
    PasswordStrengthLevel,
    PasswordValidationResult,
    PasswordChangeRequest,
    PasswordHistoryEntry,
    PasswordPolicyConfig,
    PasswordResetRequest,
    PasswordSecurityEvent,
    PasswordAnalysisResult,
    DefaultPasswordPattern,
    PasswordPolicy,
    COMMON_PASSWORDS,
    KEYBOARD_PATTERNS,
    DEFAULT_PASSWORD_PATTERNS
)

__all__ = [
    # Student models
    "Student",
    "StudentBase",
    "StudentCreate",
    "StudentUpdate",

    # User models
    "User",
    "UserBase",
    "UserCreate",
    "UserUpdate",

    # Student Authentication models
    "StudentAuth",
    "StudentAuthBase",
    "StudentAuthCreate",
    "StudentAuthEventType",
    "StudentAuthQuery",
    "StudentAuthSummary",

    # Password validation models
    "PasswordRequirement",
    "PasswordStrength",
    "PasswordStrengthLevel",
    "PasswordValidationResult",
    "PasswordChangeRequest",
    "PasswordHistoryEntry",
    "PasswordPolicyConfig",
    "PasswordResetRequest",
    "PasswordSecurityEvent",
    "PasswordAnalysisResult",
    "DefaultPasswordPattern",
    "PasswordPolicy",

    # Password constants
    "COMMON_PASSWORDS",
    "KEYBOARD_PATTERNS",
    "DEFAULT_PASSWORD_PATTERNS",
]