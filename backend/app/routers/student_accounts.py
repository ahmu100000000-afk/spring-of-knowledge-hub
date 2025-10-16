"""
Student Account Management Router

API endpoints for managing student authentication accounts.
This router provides endpoints for account management operations
including activation, deactivation, password reset, and status checking.
"""

from typing import List, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
from pydantic import BaseModel, Field
import logging

from ..db import get_student_collection
from ..services.student_account_service import student_account_service
from ..utils.dynamic_rbac import get_current_user_permissions
from ..utils.audit_logger import get_audit_logger

router = APIRouter()
logger = logging.getLogger(__name__)

# Request/Response Models
class StudentAccountActivationRequest(BaseModel):
    student_id: str = Field(..., description="Student identifier")
    reason: Optional[str] = Field(None, description="Reason for activation")

class StudentAccountDeactivationRequest(BaseModel):
    student_id: str = Field(..., description="Student identifier")
    reason: Optional[str] = Field(None, description="Reason for deactivation")

class StudentPasswordResetRequest(BaseModel):
    student_id: str = Field(..., description="Student identifier")
    new_password: Optional[str] = Field(None, description="New password (if not provided, generates default)")
    force_change: bool = Field(True, description="Force password change on next login")

class BulkStudentAccountRequest(BaseModel):
    student_ids: List[str] = Field(..., description="List of student identifiers")
    reason: Optional[str] = Field(None, description="Reason for bulk operation")

@router.post("/activate/{student_id}")
async def activate_student_account(
    student_id: str,
    request: StudentAccountActivationRequest,
    current_user: dict = Depends(get_current_user_permissions)
):
    """
    Activate a student account

    This endpoint activates a student's authentication account,
    allowing them to log in to the system.
    """
    # Check permissions
    user_permissions = set(current_user.get('permissions', []))
    if 'student.manage' not in user_permissions and 'student.activate' not in user_permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission 'student.manage' or 'student.activate' required"
        )

    try:
        result = await student_account_service.activate_student_account(
            student_id=student_id,
            user_id=current_user.get('user_id', current_user.get('id')),
            reason=request.reason
        )

        # Log audit event
        try:
            audit_logger = get_audit_logger()
            await audit_logger.log_event(
                action="student_account_activated",
                resource_type="student_account",
                resource_id=student_id,
                user_id=current_user['user_id'],
                details={
                    "student_id": student_id,
                    "reason": request.reason,
                    "account_status": result["account_status"]
                },
                success=True
            )
        except Exception as e:
            logger.error(f"Audit logging failed: {e}")

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error activating student account {student_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to activate student account: {str(e)}"
        )

@router.post("/deactivate/{student_id}")
async def deactivate_student_account(
    student_id: str,
    request: StudentAccountDeactivationRequest,
    current_user: dict = Depends(get_current_user_permissions)
):
    """
    Deactivate a student account

    This endpoint deactivates a student's authentication account,
    preventing them from logging in to the system.
    """
    # Check permissions
    user_permissions = set(current_user.get('permissions', []))
    if 'student.manage' not in user_permissions and 'student.deactivate' not in user_permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission 'student.manage' or 'student.deactivate' required"
        )

    try:
        result = await student_account_service.deactivate_student_account(
            student_id=student_id,
            user_id=current_user.get('user_id', current_user.get('id')),
            reason=request.reason
        )

        # Log audit event
        try:
            audit_logger = get_audit_logger()
            await audit_logger.log_event(
                action="student_account_deactivated",
                resource_type="student_account",
                resource_id=student_id,
                user_id=current_user['user_id'],
                details={
                    "student_id": student_id,
                    "reason": request.reason,
                    "account_status": result["account_status"]
                },
                success=True
            )
        except Exception as e:
            logger.error(f"Audit logging failed: {e}")

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deactivating student account {student_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to deactivate student account: {str(e)}"
        )

@router.post("/reset-password/{student_id}")
async def reset_student_password(
    student_id: str,
    request: StudentPasswordResetRequest,
    current_user: dict = Depends(get_current_user_permissions)
):
    """
    Reset a student's password

    This endpoint resets a student's password to either a provided
    password or generates a new default password.
    """
    # Check permissions
    user_permissions = set(current_user.get('permissions', []))
    if 'student.manage' not in user_permissions and 'student.reset_password' not in user_permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission 'student.manage' or 'student.reset_password' required"
        )

    try:
        result = await student_account_service.reset_student_password(
            student_id=student_id,
            user_id=current_user.get('user_id', current_user.get('id')),
            new_password=request.new_password,
            force_change=request.force_change
        )

        # Log audit event (but don't log the actual password)
        try:
            audit_logger = get_audit_logger()
            await audit_logger.log_event(
                action="student_password_reset",
                resource_type="student_account",
                resource_id=student_id,
                user_id=current_user['user_id'],
                details={
                    "student_id": student_id,
                    "is_default_password": result["is_default_password"],
                    "force_change": request.force_change,
                    "reset_method": "admin_reset"
                },
                success=True
            )
        except Exception as e:
            logger.error(f"Audit logging failed: {e}")

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resetting student password {student_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reset student password: {str(e)}"
        )

@router.get("/status/{student_id}")
async def get_student_account_status(
    student_id: str,
    current_user: dict = Depends(get_current_user_permissions)
):
    """
    Get student account status

    This endpoint returns detailed information about a student's
    authentication account status.
    """
    # Check permissions
    user_permissions = set(current_user.get('permissions', []))
    if 'student.read' not in user_permissions and 'student.manage' not in user_permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission 'student.read' or 'student.manage' required"
        )

    try:
        result = await student_account_service.get_student_account_status(student_id)
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting student account status {student_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get student account status: {str(e)}"
        )

@router.post("/bulk-activate")
async def bulk_activate_student_accounts(
    request: BulkStudentAccountRequest,
    current_user: dict = Depends(get_current_user_permissions)
):
    """
    Activate multiple student accounts

    This endpoint activates multiple student authentication accounts
    in a single operation.
    """
    # Check permissions
    user_permissions = set(current_user.get('permissions', []))
    if 'student.manage' not in user_permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission 'student.manage' required"
        )

    results = {
        "total_students": len(request.student_ids),
        "successful_activations": 0,
        "failed_activations": 0,
        "activation_results": [],
        "errors": []
    }

    for student_id in request.student_ids:
        try:
            result = await student_account_service.activate_student_account(
                student_id=student_id,
                user_id=current_user.get('user_id', current_user.get('id')),
                reason=request.reason
            )
            results["successful_activations"] += 1
            results["activation_results"].append({
                "student_id": student_id,
                "success": True,
                "account_status": result["account_status"]
            })

        except Exception as e:
            results["failed_activations"] += 1
            error_info = {
                "student_id": student_id,
                "error": str(e),
                "success": False
            }
            results["errors"].append(error_info)
            logger.error(f"Bulk activation failed for student {student_id}: {str(e)}")

    # Log audit event
    try:
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action="student_accounts_bulk_activated",
            resource_type="student_account",
            user_id=current_user['user_id'],
            details={
                "total_students": results["total_students"],
                "successful_activations": results["successful_activations"],
                "failed_activations": results["failed_activations"],
                "reason": request.reason
            },
            success=results["failed_activations"] == 0
        )
    except Exception as e:
        logger.error(f"Audit logging failed: {e}")

    return results

@router.post("/bulk-deactivate")
async def bulk_deactivate_student_accounts(
    request: BulkStudentAccountRequest,
    current_user: dict = Depends(get_current_user_permissions)
):
    """
    Deactivate multiple student accounts

    This endpoint deactivates multiple student authentication accounts
    in a single operation.
    """
    # Check permissions
    user_permissions = set(current_user.get('permissions', []))
    if 'student.manage' not in user_permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission 'student.manage' required"
        )

    results = {
        "total_students": len(request.student_ids),
        "successful_deactivations": 0,
        "failed_deactivations": 0,
        "deactivation_results": [],
        "errors": []
    }

    for student_id in request.student_ids:
        try:
            result = await student_account_service.deactivate_student_account(
                student_id=student_id,
                user_id=current_user.get('user_id', current_user.get('id')),
                reason=request.reason
            )
            results["successful_deactivations"] += 1
            results["deactivation_results"].append({
                "student_id": student_id,
                "success": True,
                "account_status": result["account_status"]
            })

        except Exception as e:
            results["failed_deactivations"] += 1
            error_info = {
                "student_id": student_id,
                "error": str(e),
                "success": False
            }
            results["errors"].append(error_info)
            logger.error(f"Bulk deactivation failed for student {student_id}: {str(e)}")

    # Log audit event
    try:
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action="student_accounts_bulk_deactivated",
            resource_type="student_account",
            user_id=current_user['user_id'],
            details={
                "total_students": results["total_students"],
                "successful_deactivations": results["successful_deactivations"],
                "failed_deactivations": results["failed_deactivations"],
                "reason": request.reason
            },
            success=results["failed_deactivations"] == 0
        )
    except Exception as e:
        logger.error(f"Audit logging failed: {e}")

    return results

@router.post("/bulk-reset-password")
async def bulk_reset_student_passwords(
    request: BulkStudentAccountRequest,
    force_change: bool = Query(True, description="Force password change on next login"),
    current_user: dict = Depends(get_current_user_permissions)
):
    """
    Reset passwords for multiple students

    This endpoint resets passwords for multiple student accounts
    to their default passwords in a single operation.
    """
    # Check permissions
    user_permissions = set(current_user.get('permissions', []))
    if 'student.manage' not in user_permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission 'student.manage' required"
        )

    results = {
        "total_students": len(request.student_ids),
        "successful_resets": 0,
        "failed_resets": 0,
        "reset_results": [],
        "errors": [],
        "generated_passwords": {}  # Store generated passwords for response
    }

    for student_id in request.student_ids:
        try:
            # Generate default password for each student
            reset_result = await student_account_service.reset_student_password(
                student_id=student_id,
                user_id=current_user.get('user_id', current_user.get('id')),
                new_password=None,  # Generate default password
                force_change=force_change
            )
            results["successful_resets"] += 1
            results["reset_results"].append({
                "student_id": student_id,
                "success": True,
                "is_default_password": reset_result["is_default_password"],
                "password_change_required": reset_result["password_change_required"]
            })

            # Store generated password (only for default passwords)
            if reset_result.get("is_default_password"):
                results["generated_passwords"][student_id] = reset_result["new_password"]

        except Exception as e:
            results["failed_resets"] += 1
            error_info = {
                "student_id": student_id,
                "error": str(e),
                "success": False
            }
            results["errors"].append(error_info)
            logger.error(f"Bulk password reset failed for student {student_id}: {str(e)}")

    # Log audit event (but don't log actual passwords)
    try:
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action="student_accounts_bulk_password_reset",
            resource_type="student_account",
            user_id=current_user['user_id'],
            details={
                "total_students": results["total_students"],
                "successful_resets": results["successful_resets"],
                "failed_resets": results["failed_resets"],
                "force_change": force_change,
                "reason": request.reason
            },
            success=results["failed_resets"] == 0
        )
    except Exception as e:
        logger.error(f"Audit logging failed: {e}")

    return results