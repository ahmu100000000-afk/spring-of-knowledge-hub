"""
Student Password Reset API Routes

API endpoints for resetting student passwords to default format.
Includes individual and bulk reset functionality for administrators.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request, Body
from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime

from ..services.student_password_reset_service import student_password_reset_service
from ..utils.dynamic_rbac import get_current_user_permissions
from ..utils.audit_logger import get_audit_logger


router = APIRouter(prefix="/admin/students/password-reset", tags=["student-password-reset"])


class SinglePasswordResetRequest(BaseModel):
    """Request model for single student password reset"""
    student_id: str = Field(..., description="Student ID to reset password for")
    force_reset: bool = Field(default=False, description="Force reset even if password is already default")

    @validator('student_id')
    def validate_student_id(cls, v):
        if not v or not v.strip():
            raise ValueError("Student ID cannot be empty")
        return v.strip()


class BulkPasswordResetRequest(BaseModel):
    """Request model for bulk student password reset"""
    student_ids: Optional[List[str]] = Field(None, description="List of student IDs to reset")
    filter_options: Optional[Dict[str, Any]] = Field(None, description="Filter criteria for bulk reset")
    force_reset: bool = Field(default=False, description="Force reset even if password is already default")

    @validator('student_ids')
    def validate_student_ids(cls, v):
        if v is not None:
            if not isinstance(v, list) or len(v) == 0:
                raise ValueError("Student IDs must be a non-empty list")
            if len(v) > 1000:  # Prevent overly large requests
                raise ValueError("Cannot reset more than 1000 students at once")
        return v

    @validator('filter_options')
    def validate_filter_options(cls, v):
        if v is not None and not isinstance(v, dict):
            raise ValueError("Filter options must be a dictionary")
        return v


class PasswordResetFilterOptions(BaseModel):
    """Filter options for bulk password reset"""
    grade_level: Optional[str] = Field(None, description="Filter by grade level")
    branch_id: Optional[str] = Field(None, description="Filter by branch ID")
    status: Optional[str] = Field(None, description="Filter by student status")
    class_id: Optional[str] = Field(None, description="Filter by class ID")


class PasswordResetResponse(BaseModel):
    """Response model for password reset operations"""
    success: bool
    message: str
    timestamp: str


class SinglePasswordResetResponse(BaseModel):
    """Response model for single student password reset"""
    success: bool
    message: str
    student_id: str
    student_name: str
    default_password: str
    reset_by: str
    requires_change: bool
    timestamp: str


class BulkPasswordResetResponse(BaseModel):
    """Response model for bulk password reset"""
    success: bool
    message: str
    total_students: int
    successful_resets: int
    failed_resets: int
    reset_details: List[Dict[str, Any]]
    reset_by: str
    timestamp: str


class DefaultPasswordPreviewResponse(BaseModel):
    """Response model for default password preview"""
    success: bool
    student_id: str
    student_name: str
    default_password: str
    password_format: str
    current_status: Dict[str, Any]
    timestamp: str


class BulkResetSummaryResponse(BaseModel):
    """Response model for bulk reset summary"""
    success: bool
    summary: Dict[str, Any]
    filter_options: Optional[Dict[str, Any]]
    timestamp: str


def check_admin_permissions(current_user: Dict[str, Any]) -> None:
    """
    Check if current user has admin permissions for password reset

    Args:
        current_user: Current user data from authentication

    Raises:
        HTTPException: If user lacks required permissions
    """
    user_permissions = set(current_user.get('permissions', []))
    user_role = current_user.get('role', '')

    # Check for superadmin or specific admin permissions
    can_reset_passwords = (
        'student.reset_password' in user_permissions or
        'student.manage' in user_permissions or
        user_role in ['superadmin', 'super_admin', 'admin']
    )

    if not can_reset_passwords:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You don't have permission to reset student passwords. Required: student.reset_password or student.manage"
        )


@router.post("/single", response_model=SinglePasswordResetResponse)
async def reset_single_student_password(
    request_data: SinglePasswordResetRequest,
    request: Request,
    current_user: Dict[str, Any] = Depends(get_current_user_permissions)
):
    """
    Reset a single student's password to default format

    Args:
        request_data: Password reset request data
        request: HTTP request object
        current_user: Current authenticated user

    Returns:
        Single student password reset response

    Raises:
        HTTPException: For various error conditions
    """
    # Check permissions
    check_admin_permissions(current_user)

    try:
        # Perform password reset
        result = await student_password_reset_service.reset_student_to_default_password(
            student_id=request_data.student_id,
            admin_user_id=current_user['user_id'],
            request=request,
            force_reset=request_data.force_reset
        )

        # Log audit event
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action="student_password_reset",
            resource_type="student",
            resource_id=request_data.student_id,
            user_id=current_user['user_id'],
            details={
                "student_id": request_data.student_id,
                "reset_type": "single",
                "force_reset": request_data.force_reset,
                "default_password_preview": result["default_password"][:3] + "***"
            },
            success=True
        )

        return SinglePasswordResetResponse(**result)

    except HTTPException as e:
        # Re-raise HTTP exceptions as-is
        raise e
    except Exception as e:
        # Log unexpected errors
        import logging
        logging.error(f"Unexpected error in single student password reset: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during password reset"
        )


@router.post("/bulk", response_model=BulkPasswordResetResponse)
async def reset_bulk_student_passwords(
    request_data: BulkPasswordResetRequest,
    request: Request,
    current_user: Dict[str, Any] = Depends(get_current_user_permissions)
):
    """
    Reset multiple students' passwords to default format

    Args:
        request_data: Bulk password reset request data
        request: HTTP request object
        current_user: Current authenticated user

    Returns:
        Bulk password reset response

    Raises:
        HTTPException: For various error conditions
    """
    # Check permissions
    check_admin_permissions(current_user)

    try:
        # Perform bulk password reset
        result = await student_password_reset_service.bulk_reset_students_to_default(
            student_ids=request_data.student_ids or [],
            admin_user_id=current_user['user_id'],
            request=request,
            filter_options=request_data.filter_options
        )

        # Log audit event
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action="students_password_reset_bulk",
            resource_type="students",
            resource_id="bulk_operation",
            user_id=current_user['user_id'],
            details={
                "total_students": result["total_students"],
                "successful_resets": result["successful_resets"],
                "failed_resets": result["failed_resets"],
                "filter_options": request_data.filter_options or {"student_ids": request_data.student_ids},
                "force_reset": request_data.force_reset
            },
            success=True
        )

        return BulkPasswordResetResponse(**result)

    except HTTPException as e:
        # Re-raise HTTP exceptions as-is
        raise e
    except Exception as e:
        # Log unexpected errors
        import logging
        logging.error(f"Unexpected error in bulk student password reset: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during bulk password reset"
        )


@router.get("/preview/{student_id}", response_model=DefaultPasswordPreviewResponse)
async def preview_default_password(
    student_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user_permissions)
):
    """
    Preview what the default password would be for a student without actually resetting it

    Args:
        student_id: Student identifier
        current_user: Current authenticated user

    Returns:
        Default password preview response

    Raises:
        HTTPException: For various error conditions
    """
    # Check permissions
    check_admin_permissions(current_user)

    try:
        # Get default password preview
        result = await student_password_reset_service.get_default_password_preview(student_id)

        # Log audit event (read-only operation)
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action="student_password_preview",
            resource_type="student",
            resource_id=student_id,
            user_id=current_user['user_id'],
            details={
                "student_id": student_id,
                "default_password_preview": result["default_password"][:3] + "***"
            },
            success=True
        )

        return DefaultPasswordPreviewResponse(**result)

    except HTTPException as e:
        # Re-raise HTTP exceptions as-is
        raise e
    except Exception as e:
        # Log unexpected errors
        import logging
        logging.error(f"Unexpected error in default password preview: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while previewing default password"
        )


@router.post("/summary", response_model=BulkResetSummaryResponse)
async def get_bulk_reset_summary(
    filter_options: Optional[PasswordResetFilterOptions] = None,
    current_user: Dict[str, Any] = Depends(get_current_user_permissions)
):
    """
    Get summary of what would be affected by a bulk reset operation

    Args:
        filter_options: Filter criteria for summary
        current_user: Current authenticated user

    Returns:
        Bulk reset summary response

    Raises:
        HTTPException: For various error conditions
    """
    # Check permissions
    check_admin_permissions(current_user)

    try:
        # Convert filter options to dict
        filter_dict = None
        if filter_options:
            filter_dict = {
                k: v for k, v in filter_options.dict().items() if v is not None
            }

        # Get bulk reset summary
        result = await student_password_reset_service.get_bulk_reset_summary(filter_dict)

        # Log audit event (read-only operation)
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action="students_password_reset_summary",
            resource_type="students",
            resource_id="summary_request",
            user_id=current_user['user_id'],
            details={
                "filter_options": filter_dict or {},
                "total_students": result["summary"]["total_students"]
            },
            success=True
        )

        return BulkResetSummaryResponse(**result)

    except HTTPException as e:
        # Re-raise HTTP exceptions as-is
        raise e
    except Exception as e:
        # Log unexpected errors
        import logging
        logging.error(f"Unexpected error in bulk reset summary: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while generating reset summary"
        )


@router.get("/formats", response_model=Dict[str, str])
async def get_password_format_info(
    current_user: Dict[str, Any] = Depends(get_current_user_permissions)
):
    """
    Get information about password formats used in the system

    Args:
        current_user: Current authenticated user

    Returns:
        Dictionary with password format information
    """
    # Check permissions
    check_admin_permissions(current_user)

    return {
        "default_format": "firstname.grandfathername321",
        "alternative_formats": [
            "firstname.grandfathername123",
            "firstname.grandfathername2025",
            "firstname.grandfathername2024",
            "firstname321"
        ],
        "examples": {
            "john.doe321": "John Doe (father: Smith)",
            "mary.smith321": "Mary Smith (father: Robert)",
            "ahmed.ali321": "Ahmed Ali (father: Mohamed)"
        },
        "description": "Default password format uses student's first name and grandfather's name (or last name if grandfather not available) followed by 321",
        "security_notes": [
            "Students are forced to change default passwords on first login",
            "Password history prevents immediate reuse of old passwords",
            "Account lockout after 5 failed attempts for 15 minutes",
            "All password changes are logged for audit purposes"
        ]
    }


@router.get("/history/{student_id}")
async def get_password_reset_history(
    student_id: str,
    limit: int = 20,
    offset: int = 0,
    current_user: Dict[str, Any] = Depends(get_current_user_permissions)
):
    """
    Get password reset history for a specific student

    Args:
        student_id: Student identifier
        limit: Maximum number of records to return
        offset: Number of records to skip
        current_user: Current authenticated user

    Returns:
        Password reset history

    Raises:
        HTTPException: For various error conditions
    """
    # Check permissions
    check_admin_permissions(current_user)

    try:
        # Get password change history from student password service
        from ..services.student_password_service import student_password_service

        result = await student_password_service.get_password_change_history(
            student_id=student_id,
            limit=limit,
            offset=offset
        )

        # Filter for reset events specifically
        reset_events = []
        for event in result.get("password_changes", []):
            if "reset" in event.get("error_message", "").lower():
                reset_events.append(event)

        return {
            "student_id": student_id,
            "password_resets": reset_events,
            "total_resets": len(reset_events),
            "limit": limit,
            "offset": offset
        }

    except Exception as e:
        import logging
        logging.error(f"Error getting password reset history: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve password reset history"
        )