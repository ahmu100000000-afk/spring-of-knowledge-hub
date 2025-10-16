"""
Student authentication API routes
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime

from ..db import get_student_collection, get_student_auth_events_collection
from ..services.student_auth_service import StudentAuthService
from ..services.student_password_service import student_password_service
from ..models.student_auth import StudentAuthEventType
from ..models.student_password import (
    PasswordChangeRequest, PasswordChangeResponse, PasswordValidationError,
    PasswordChangeHistoryResponse, AdminPasswordResetRequest,
    AdminPasswordResetResponse, TemporaryPasswordResponse,
    PasswordValidationRequest, PasswordValidationResponse
)
from ..utils.rate_limit import rate_limiter


router = APIRouter(prefix="/auth/student", tags=["student-authentication"])


class StudentLoginRequest(BaseModel):
    """Student login request model"""
    student_id: str = Field(..., description="Student ID for authentication")
    password: str = Field(..., min_length=1, description="Student password")

    @validator('student_id')
    def validate_student_id(cls, v):
        if not v or not v.strip():
            raise ValueError("Student ID cannot be empty")
        return v.strip()

    @validator('password')
    def validate_password(cls, v):
        if not v:
            raise ValueError("Password cannot be empty")
        return v


class StudentLoginResponse(BaseModel):
    """Student login response model"""
    success: bool
    requires_password_change: bool
    access_token: Optional[str] = None
    token_type: Optional[str] = None
    expires_in: Optional[int] = None
    student: Optional[dict] = None
    message: Optional[str] = None


class StudentAccountStatus(BaseModel):
    """Student account status model"""
    student_id: str
    is_locked: bool
    failed_login_attempts: int
    last_login_at: Optional[datetime] = None
    account_locked_until: Optional[datetime] = None
    status: str
    password_changed: bool


class UnlockAccountRequest(BaseModel):
    """Request model for unlocking student account"""
    student_id: str = Field(..., description="Student ID to unlock")
    duration_minutes: Optional[int] = Field(15, description="Lock duration in minutes")
    reason: Optional[str] = Field("Manual unlock", description="Reason for unlock")


def get_student_auth_service(
    students_collection=Depends(get_student_collection),
    auth_events_collection=Depends(get_student_auth_events_collection)
) -> StudentAuthService:
    """Dependency to get student authentication service"""
    return StudentAuthService(students_collection, auth_events_collection)


async def get_client_info(request: Request) -> tuple[str, str]:
    """Extract client IP address and user agent from request"""
    # Get client IP address
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        ip_address = forwarded_for.split(",")[0].strip()
    else:
        ip_address = request.client.host or "unknown"

    # Get user agent
    user_agent = request.headers.get("User-Agent", "unknown")

    return ip_address, user_agent


@router.post("/login", response_model=StudentLoginResponse)
async def student_login(
    login_data: StudentLoginRequest,
    request: Request,
    auth_service: StudentAuthService = Depends(get_student_auth_service)
):
    """
    Student login endpoint using student_id and password

    Args:
        login_data: Student login credentials
        request: HTTP request object
        auth_service: Student authentication service

    Returns:
        Login response with authentication token and student info
    """
    # Apply rate limiting
    client_ip, user_agent = await get_client_info(request)
    await rate_limiter.check_rate_limit(client_ip, max_requests=5, window_seconds=60)

    try:
        result = await auth_service.authenticate_student(
            student_id=login_data.student_id,
            password=login_data.password,
            ip_address=client_ip,
            user_agent=user_agent
        )

        return StudentLoginResponse(**result)

    except HTTPException as e:
        # Re-raise HTTP exceptions as-is
        raise e
    except Exception as e:
        # Log unexpected errors
        import logging
        logging.error(f"Unexpected error in student login: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during login"
        )


@router.get("/status/{student_id}", response_model=StudentAccountStatus)
async def get_student_status(
    student_id: str,
    auth_service: StudentAuthService = Depends(get_student_auth_service)
):
    """
    Get current account status for a student

    Args:
        student_id: Student ID to check
        auth_service: Student authentication service

    Returns:
        Student account status information
    """
    try:
        status_info = await auth_service.get_student_account_status(student_id)
        return StudentAccountStatus(**status_info)
    except HTTPException as e:
        raise e
    except Exception as e:
        import logging
        logging.error(f"Error getting student status: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve student account status"
        )


@router.post("/unlock/{student_id}")
async def unlock_student_account(
    student_id: str,
    unlock_data: Optional[UnlockAccountRequest] = None,
    auth_service: StudentAuthService = Depends(get_student_auth_service)
):
    """
    Unlock a student account (admin endpoint)

    Args:
        student_id: Student ID to unlock
        unlock_data: Unlock request details (optional)
        auth_service: Student authentication service

    Returns:
        Success/failure response
    """
    try:
        # If unlock_data is provided, use it, otherwise just unlock
        if unlock_data and unlock_data.student_id != student_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Student ID in URL and request body must match"
            )

        success = await auth_service.unlock_student_account(student_id)

        if success:
            return {
                "success": True,
                "message": f"Student account {student_id} has been unlocked successfully"
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Student not found or account is not locked"
            )

    except HTTPException as e:
        raise e
    except Exception as e:
        import logging
        logging.error(f"Error unlocking student account: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to unlock student account"
        )


@router.post("/lock/{student_id}")
async def lock_student_account(
    student_id: str,
    lock_data: UnlockAccountRequest,
    auth_service: StudentAuthService = Depends(get_student_auth_service)
):
    """
    Lock a student account (admin endpoint)

    Args:
        student_id: Student ID to lock
        lock_data: Lock request details
        auth_service: Student authentication service

    Returns:
        Success/failure response
    """
    try:
        if lock_data.student_id != student_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Student ID in URL and request body must match"
            )

        success = await auth_service.lock_student_account(
            student_id=student_id,
            duration_minutes=lock_data.duration_minutes,
            reason=lock_data.reason
        )

        if success:
            return {
                "success": True,
                "message": f"Student account {student_id} has been locked for {lock_data.duration_minutes} minutes"
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Student not found"
            )

    except HTTPException as e:
        raise e
    except Exception as e:
        import logging
        logging.error(f"Error locking student account: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to lock student account"
        )


@router.post("/logout")
async def student_logout():
    """
    Student logout endpoint

    Note: Since we're using JWT tokens, actual logout is handled by client-side token deletion.
    This endpoint can be used to log the logout event for audit purposes.
    """
    return {
        "success": True,
        "message": "Logout successful. Please delete your access token."
    }


@router.get("/events/{student_id}")
async def get_student_auth_events(
    student_id: str,
    limit: int = 50,
    offset: int = 0,
    auth_events_collection=Depends(get_student_auth_events_collection)
):
    """
    Get authentication events for a student (admin endpoint)

    Args:
        student_id: Student ID to get events for
        limit: Maximum number of events to return
        offset: Number of events to skip
        auth_events_collection: Authentication events collection

    Returns:
        List of authentication events
    """
    try:
        # Get authentication events for the student
        cursor = auth_events_collection.find(
            {"student_id": student_id}
        ).sort("timestamp", -1).skip(offset).limit(limit)

        events = []
        async for event in cursor:
            event["_id"] = str(event["_id"])
            events.append(event)

        return {
            "student_id": student_id,
            "events": events,
            "total_count": await auth_events_collection.count_documents({"student_id": student_id})
        }

    except Exception as e:
        import logging
        logging.error(f"Error getting student auth events: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve authentication events"
        )


# Password Management Endpoints

@router.post("/change-password", response_model=PasswordChangeResponse)
async def change_student_password(
    password_data: PasswordChangeRequest,
    request: Request
):
    # Apply rate limiting
    client_ip, _ = await get_client_info(request)
    await rate_limiter.check_rate_limit(client_ip, max_requests=3, window_seconds=300)  # 3 password changes per 5 minutes
    """
    Change student password with comprehensive validation

    Args:
        password_data: Password change request data
        request: HTTP request object for IP/User-Agent tracking

    Returns:
        Password change response with strength information

    Raises:
        HTTPException: For various error conditions
    """
    try:
        result = await student_password_service.change_student_password(
            student_id="",  # Will be set from JWT token in future implementation
            current_password=password_data.current_password,
            new_password=password_data.new_password,
            confirm_password=password_data.confirm_password,
            request=request
        )

        return PasswordChangeResponse(**result)

    except HTTPException as e:
        # Re-raise HTTP exceptions as-is
        raise e
    except Exception as e:
        # Log unexpected errors
        import logging
        logging.error(f"Unexpected error in password change: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during password change"
        )


@router.post("/change-password/{student_id}", response_model=PasswordChangeResponse)
async def change_student_password_by_id(
    student_id: str,
    password_data: PasswordChangeRequest,
    request: Request
):
    # Apply rate limiting
    client_ip, _ = await get_client_info(request)
    await rate_limiter.check_rate_limit(client_ip, max_requests=3, window_seconds=300)  # 3 password changes per 5 minutes
    """
    Change student password by student ID (admin/student endpoint)

    Args:
        student_id: Student identifier
        password_data: Password change request data
        request: HTTP request object for IP/User-Agent tracking

    Returns:
        Password change response with strength information

    Raises:
        HTTPException: For various error conditions
    """
    try:
        result = await student_password_service.change_student_password(
            student_id=student_id,
            current_password=password_data.current_password,
            new_password=password_data.new_password,
            confirm_password=password_data.confirm_password,
            request=request
        )

        return PasswordChangeResponse(**result)

    except HTTPException as e:
        # Re-raise HTTP exceptions as-is
        raise e
    except Exception as e:
        # Log unexpected errors
        import logging
        logging.error(f"Unexpected error in password change: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during password change"
        )


@router.post("/validate-password", response_model=PasswordValidationResponse)
async def validate_password(
    validation_data: PasswordValidationRequest
):
    """
    Validate password strength and requirements

    Args:
        validation_data: Password validation request

    Returns:
        Password validation response with strength information
    """
    try:
        # Check if password meets basic requirements
        length_valid, length_error = student_password_service.validator.check_password_length(validation_data.password)
        complexity = student_password_service.validator.check_password_complexity(validation_data.password)
        detected_patterns = student_password_service.validator.detect_common_patterns(validation_data.password)

        # Build requirements met and missing lists
        requirements_met = []
        missing_requirements = []

        if length_valid:
            requirements_met.append("minimum_length")
        else:
            missing_requirements.append(length_error or "Password too short")

        if complexity['lowercase']:
            requirements_met.append("lowercase_letter")
        else:
            missing_requirements.append("At least one lowercase letter")

        if complexity['uppercase']:
            requirements_met.append("uppercase_letter")
        else:
            missing_requirements.append("At least one uppercase letter")

        if complexity['digit']:
            requirements_met.append("digit")
        else:
            missing_requirements.append("At least one digit")

        if complexity['special_char']:
            requirements_met.append("special_character")
        else:
            missing_requirements.append("At least one special character")

        if complexity['no_whitespace']:
            requirements_met.append("no_whitespace")
        else:
            missing_requirements.append("No whitespace allowed")

        # Check entropy
        entropy = student_password_service.validator.calculate_password_entropy(validation_data.password)
        if entropy >= student_password_service.validator.MIN_ENTROPY:
            requirements_met.append("entropy_threshold")
        else:
            missing_requirements.append(f"Password entropy too low (minimum: {student_password_service.validator.MIN_ENTROPY})")

        # Check for common patterns
        if not detected_patterns:
            requirements_met.append("no_common_patterns")

        # Calculate overall validity
        is_valid = (
            length_valid and
            all(complexity.values()) and
            entropy >= student_password_service.validator.MIN_ENTROPY and
            not detected_patterns
        )

        # Calculate strength score if requested
        strength_score = None
        if validation_data.check_strength:
            strength_score, _, _ = student_password_service.validator.get_password_strength_score(validation_data.password)

        return PasswordValidationResponse(
            is_valid=is_valid,
            strength_score=strength_score,
            requirements_met=requirements_met,
            missing_requirements=missing_requirements,
            entropy=entropy,
            detected_patterns=detected_patterns
        )

    except Exception as e:
        import logging
        logging.error(f"Error validating password: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to validate password"
        )


@router.get("/password-history/{student_id}", response_model=PasswordChangeHistoryResponse)
async def get_password_change_history(
    student_id: str,
    limit: int = 10,
    offset: int = 0
):
    """
    Get password change history for a student (admin endpoint)

    Args:
        student_id: Student identifier
        limit: Maximum number of records to return
        offset: Number of records to skip

    Returns:
        Password change history response
    """
    try:
        result = await student_password_service.get_password_change_history(
            student_id=student_id,
            limit=limit,
            offset=offset
        )

        return PasswordChangeHistoryResponse(**result)

    except HTTPException as e:
        raise e
    except Exception as e:
        import logging
        logging.error(f"Error getting password change history: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve password change history"
        )


@router.post("/admin/reset-password", response_model=AdminPasswordResetResponse)
async def admin_reset_student_password(
    reset_data: AdminPasswordResetRequest,
    request: Request
):
    """
    Admin endpoint to reset student password

    Args:
        reset_data: Password reset request data
        request: HTTP request object for logging

    Returns:
        Password reset response

    Raises:
        HTTPException: For various error conditions
    """
    try:
        # TODO: Add proper admin authentication check
        # This should verify that the current user has admin privileges
        admin_user_id = "current_admin_user"  # Placeholder - should come from JWT token

        result = await student_password_service.reset_student_password(
            student_id=reset_data.student_id,
            new_password=reset_data.new_password,
            admin_user_id=admin_user_id,
            request=request
        )

        return AdminPasswordResetResponse(**result)

    except HTTPException as e:
        raise e
    except Exception as e:
        import logging
        logging.error(f"Error in admin password reset: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to reset student password"
        )


@router.post("/generate-temporary-password/{student_id}", response_model=TemporaryPasswordResponse)
async def generate_temporary_password(
    student_id: str
):
    """
    Generate temporary password for a student (admin endpoint)

    Args:
        student_id: Student identifier

    Returns:
        Temporary password response

    Raises:
        HTTPException: For various error conditions
    """
    try:
        # TODO: Add proper admin authentication check
        # This should verify that the current user has admin privileges

        # Generate temporary password
        temp_password = await student_password_service.generate_temporary_password(student_id)

        # Calculate expiration time (24 hours from now)
        from datetime import timedelta
        expires_at = datetime.utcnow() + timedelta(hours=24)

        return TemporaryPasswordResponse(
            success=True,
            message="Temporary password generated successfully",
            temporary_password=temp_password,
            student_id=student_id,
            expires_at=expires_at,
            timestamp=datetime.utcnow()
        )

    except HTTPException as e:
        raise e
    except Exception as e:
        import logging
        logging.error(f"Error generating temporary password: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate temporary password"
        )


@router.post("/verify-current-password")
async def verify_current_password_endpoint(
    student_id: str,
    current_password: str
):
    """
    Verify current student password

    Args:
        student_id: Student identifier
        current_password: Password to verify

    Returns:
        Verification result
    """
    try:
        is_valid = await student_password_service.verify_current_password(
            student_id=student_id,
            current_password=current_password
        )

        return {
            "valid": is_valid,
            "message": "Password is correct" if is_valid else "Password is incorrect"
        }

    except Exception as e:
        import logging
        logging.error(f"Error verifying current password: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify password"
        )