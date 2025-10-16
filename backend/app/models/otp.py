"""
OTP (One-Time Password) model for multi-factor authentication
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime, timezone
import secrets
import hashlib
from bson import ObjectId

class OTPBase(BaseModel):
    email: str = Field(..., description="User email address")
    purpose: str = Field(default="login", description="Purpose of OTP (login, password_reset, etc.)")

class OTPCreate(OTPBase):
    pass

class OTP(OTPBase):
    id: str
    hashed_code: str = Field(..., description="Hashed OTP code")
    expires_at: datetime = Field(..., description="OTP expiration time")
    attempts: int = Field(default=0, description="Number of verification attempts")
    max_attempts: int = Field(default=3, description="Maximum allowed attempts")
    is_verified: bool = Field(default=False, description="Whether OTP has been verified")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class OTPVerification(BaseModel):
    email: str
    code: str = Field(..., min_length=6, max_length=6, description="6-digit OTP code")

class OTPVerificationResponse(BaseModel):
    success: bool
    message: str
    requires_otp: bool = False

class OTPService:
    """Service for generating and verifying OTP codes"""

    @staticmethod
    def generate_otp_code(length: int = 6) -> str:
        """Generate a secure random OTP code"""
        return ''.join(secrets.choice('0123456789') for _ in range(length))

    @staticmethod
    def hash_otp_code(code: str, salt: str = None) -> str:
        """Hash an OTP code securely"""
        if salt is None:
            salt = secrets.token_hex(16)

        # Use SHA-256 with salt for secure hashing
        combined = f"{code}{salt}".encode('utf-8')
        hashed = hashlib.sha256(combined).hexdigest()
        return f"{salt}${hashed}"

    @staticmethod
    def verify_otp_hash(code: str, hashed_code: str) -> bool:
        """Verify an OTP code against its hash"""
        try:
            salt, stored_hash = hashed_code.split('$')
            combined = f"{code}{salt}".encode('utf-8')
            computed_hash = hashlib.sha256(combined).hexdigest()
            return computed_hash == stored_hash
        except ValueError:
            return False

    @staticmethod
    def is_expired(expires_at: datetime) -> bool:
        """Check if OTP has expired"""
        now = datetime.now(timezone.utc)

        # Handle both timezone-aware and naive datetime objects
        if expires_at.tzinfo is None:
            # If expires_at is naive, assume it's UTC
            expires_at_utc = expires_at.replace(tzinfo=timezone.utc)
        else:
            # If expires_at is timezone-aware, convert to UTC if needed
            expires_at_utc = expires_at.astimezone(timezone.utc)

        return now > expires_at_utc

    @staticmethod
    def is_max_attempts_exceeded(attempts: int, max_attempts: int) -> bool:
        """Check if maximum attempts have been exceeded"""
        return attempts >= max_attempts

# MongoDB document structure for OTP
otp_document_example = {
    "_id": ObjectId(),
    "email": "user@example.com",
    "hashed_code": "salt$hash",  # Format: salt$hash
    "expires_at": datetime.now(timezone.utc),
    "attempts": 0,
    "max_attempts": 3,
    "is_verified": False,
    "purpose": "login",
    "created_at": datetime.now(timezone.utc)
}