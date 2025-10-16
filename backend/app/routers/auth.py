"""
Authentication API routes
"""
from fastapi import APIRouter, Depends, HTTPException, status, Response
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from typing import Any
from bson import ObjectId
from datetime import datetime
import os

from ..db import get_user_collection
from ..utils.auth import create_access_token, decode_access_token, verify_password
from ..utils.dynamic_rbac import get_current_user, get_current_user_permissions
from ..utils.rate_limit import rate_limiter
from ..utils.otp_service import otp_service
from ..models.user import User
from ..models.otp import OTPVerification, OTPVerificationResponse

router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# Check if running in production
IS_PRODUCTION = os.getenv("ENVIRONMENT", "development") == "production"

# Account lockout configuration
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION = 900  # 15 minutes in seconds
failed_login_attempts = {}  # Track failed attempts by email

def _track_failed_login(email: str):
    """Track failed login attempts for account lockout."""
    if email not in failed_login_attempts:
        failed_login_attempts[email] = {
            "count": 1,
            "locked_at": datetime.utcnow()
        }
    else:
        failed_login_attempts[email]["count"] += 1
        if failed_login_attempts[email]["count"] == MAX_LOGIN_ATTEMPTS:
            failed_login_attempts[email]["locked_at"] = datetime.utcnow()

def _reset_failed_login(email: str):
    """Reset failed login counter on successful login."""
    if email in failed_login_attempts:
        del failed_login_attempts[email]

@router.post("/login")
async def login(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    users: Any = Depends(get_user_collection)
):
    """User login endpoint with secure cookie support and account lockout."""
    email = form_data.username.lower()

    # Check if account is locked out
    if email in failed_login_attempts:
        attempts_data = failed_login_attempts[email]
        if attempts_data["count"] >= MAX_LOGIN_ATTEMPTS:
            time_since_lockout = (datetime.utcnow() - attempts_data["locked_at"]).total_seconds()
            if time_since_lockout < LOCKOUT_DURATION:
                remaining_time = int(LOCKOUT_DURATION - time_since_lockout)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Account locked due to too many failed login attempts. Try again in {remaining_time // 60} minutes."
                )
            else:
                # Lockout expired, reset counter
                del failed_login_attempts[email]

    user = await users.find_one({"email": email})

    if not user:
        # Track failed attempt even if user doesn't exist (prevents user enumeration timing attacks)
        _track_failed_login(email)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")

    # Support multiple password field names for compatibility
    password_field = user.get("hashed_password") or user.get("password_hash") or user.get("password", "")

    if not password_field:
        _track_failed_login(email)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")

    password_valid = verify_password(form_data.password, password_field)

    if not password_valid:
        _track_failed_login(email)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")

    # Successful login - reset failed attempts counter
    _reset_failed_login(email)

    # Create access token with user information
    access_token = create_access_token(data={
        "sub": str(user["_id"]),
        "user_id": str(user["_id"]),
        "email": user["email"],
        "role": user.get("role", "student"),
        "branch_id": user.get("branch_id"),
        "full_name": user.get("full_name", "")
    })

    # Set secure cookie with CSRF protection
    # SameSite=Lax allows cookies on top-level navigation but prevents CSRF
    # SameSite=Strict would be more secure but breaks some legitimate flows
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,  # Prevents JavaScript access (XSS protection)
        secure=IS_PRODUCTION,  # HTTPS only in production
        samesite="lax",  # CSRF protection
        max_age=24 * 60 * 60,  # 24 hours
        path="/",
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": str(user["_id"]),
            "email": user["email"],
            "full_name": user.get("full_name"),
            "role": user.get("role"),
            "phone": user.get("phone"),
            "branch_id": user.get("branch_id"),
        }
    }

@router.post("/refresh")
async def refresh_token(current_user: dict = Depends(get_current_user_permissions)):
    """Refresh the access token for authenticated user."""
    # Create new access token with existing user data
    access_token = create_access_token(data={
        "sub": current_user.get("sub") or current_user.get("user_id"),
        "user_id": current_user.get("user_id") or current_user.get("sub"),
        "email": current_user.get("email"),
        "role": current_user.get("role", "student"),
        "branch_id": current_user.get("branch_id"),
        "full_name": current_user.get("full_name", "")
    })

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }

@router.post("/logout")
async def logout(response: Response):
    """Logout endpoint - clears the secure cookie."""
    response.delete_cookie(
        key="access_token",
        path="/",
        httponly=True,
        secure=IS_PRODUCTION,
        samesite="lax"
    )
    return {"message": "Logged out successfully"}

@router.get("/me")
async def get_current_user_info(current_user: dict = Depends(get_current_user_permissions)):
    """Get current user information with all permissions."""
    # current_user already has permissions loaded by get_current_user_permissions
    # Permissions are expanded (including .manage expansion) by the dependency
    return {
        "user_id": current_user.get("user_id") or current_user.get("sub"),
        "id": current_user.get("user_id") or current_user.get("sub"),  # Keep both for compatibility
        "email": current_user.get("email"),
        "full_name": current_user.get("full_name"),
        "role": current_user.get("role"),
        "branch_id": current_user.get("branch_id"),
        "permissions": current_user.get("permissions", [])  # All user permissions with .manage expansion
    }

# OTP Endpoints

@router.post("/send-otp")
async def send_otp(
    email: str,
    purpose: str = "login",
    users: Any = Depends(get_user_collection)
):
    """
    Send OTP code to user's email address

    Args:
        email: User's email address
        purpose: Purpose of OTP (login, password_reset, etc.)
    """
    # Validate email exists in our system
    user = await users.find_one({"email": email.lower()})

    if not user:
        # Don't reveal whether email exists for security
        return {
            "success": True,
            "message": "If this email exists in our system, an OTP has been sent.",
            "requires_otp": True
        }

    # Generate and send OTP
    success, message, otp_id = await otp_service.generate_and_send_otp(
        email=email.lower(),
        purpose=purpose,
        user_name=user.get("full_name")
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send OTP: {message}"
        )

    return {
        "success": True,
        "message": "OTP sent successfully to your email address",
        "requires_otp": True,
        "otp_id": otp_id
    }

@router.post("/verify-otp")
async def verify_otp(
    otp_data: OTPVerification,
    response: Response,
    users: Any = Depends(get_user_collection)
):
    """
    Verify OTP code and complete login process

    Args:
        otp_data: Email and OTP code
        response: FastAPI response object for setting cookies
    """
    # Verify the OTP
    otp_result = await otp_service.verify_otp(
        email=otp_data.email.lower(),
        code=otp_data.code,
        purpose="login"
    )

    if not otp_result.success:
        return {
            "success": False,
            "message": otp_result.message,
            "requires_otp": True
        }

    # OTP verified successfully - now log the user in
    user = await users.find_one({"email": otp_data.email.lower()})

    if not user:
        # This shouldn't happen if OTP was valid, but handle it
        return {
            "success": False,
            "message": "User not found. Please contact support.",
            "requires_otp": True
        }

    # Create access token
    access_token = create_access_token(data={
        "sub": str(user["_id"]),
        "user_id": str(user["_id"]),
        "email": user["email"],
        "role": user.get("role", "student"),
        "branch_id": user.get("branch_id"),
        "full_name": user.get("full_name", "")
    })

    # Set secure cookie
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=IS_PRODUCTION,
        samesite="lax",
        max_age=24 * 60 * 60,
        path="/",
    )

    return {
        "success": True,
        "message": "Login successful! OTP verified.",
        "access_token": access_token,
        "token_type": "bearer",
        "requires_otp": False,
        "user": {
            "id": str(user["_id"]),
            "email": user["email"],
            "full_name": user.get("full_name"),
            "role": user.get("role"),
            "phone": user.get("phone"),
            "branch_id": user.get("branch_id"),
        }
    }

@router.post("/login-with-otp")
async def login_with_otp(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    users: Any = Depends(get_user_collection)
):
    """
    Enhanced login endpoint that initiates OTP verification

    This endpoint validates email/password and sends OTP without completing login
    """
    email = form_data.username.lower()

    # Check if account is locked out
    if email in failed_login_attempts:
        attempts_data = failed_login_attempts[email]
        if attempts_data["count"] >= MAX_LOGIN_ATTEMPTS:
            time_since_lockout = (datetime.utcnow() - attempts_data["locked_at"]).total_seconds()
            if time_since_lockout < LOCKOUT_DURATION:
                remaining_time = int(LOCKOUT_DURATION - time_since_lockout)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Account locked due to too many failed login attempts. Try again in {remaining_time // 60} minutes."
                )
            else:
                # Lockout expired, reset counter
                del failed_login_attempts[email]

    user = await users.find_one({"email": email})

    if not user:
        # Track failed attempt even if user doesn't exist
        _track_failed_login(email)
        # Don't reveal whether email exists for security
        return {
            "success": True,
            "message": "If this email exists in our system and the password is correct, an OTP has been sent.",
            "requires_otp": True,
            "otp_sent": True
        }

    # Support multiple password field names for compatibility
    password_field = user.get("hashed_password") or user.get("password_hash") or user.get("password", "")

    if not password_field:
        _track_failed_login(email)
        # Don't reveal specific error for security
        return {
            "success": True,
            "message": "If this email exists in our system and the password is correct, an OTP has been sent.",
            "requires_otp": True,
            "otp_sent": True
        }

    password_valid = verify_password(form_data.password, password_field)

    if not password_valid:
        _track_failed_login(email)
        # Don't reveal specific error for security
        return {
            "success": True,
            "message": "If this email exists in our system and the password is correct, an OTP has been sent.",
            "requires_otp": True,
            "otp_sent": True
        }

    # Password is valid - send OTP
    success, message, otp_id = await otp_service.generate_and_send_otp(
        email=email,
        purpose="login",
        user_name=user.get("full_name")
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send OTP: {message}"
        )

    # Reset failed login attempts on successful password validation
    _reset_failed_login(email)

    return {
        "success": True,
        "message": "Password verified. OTP sent to your email address.",
        "requires_otp": True,
        "otp_sent": True,
        "otp_id": otp_id,
        "user_email": email
    }