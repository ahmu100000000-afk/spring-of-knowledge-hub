"""
Student Password Service

Service for handling student password changes, authentication, and security.
Integrates with password validation service and student authentication tracking.
"""

from typing import Dict, Optional, Tuple, Any
from datetime import datetime, timedelta
from fastapi import HTTPException, status, Request
from bson import ObjectId

from ..db import get_student_collection, get_student_auth_events_collection
from ..utils.auth import verify_password, get_password_hash
from ..models.student import Student
from ..models.student_auth import StudentAuthCreate, StudentAuthEventType
from .password_validation_service import password_validation_service, PasswordValidationError


class StudentPasswordService:
    """Service for managing student password operations"""

    def __init__(self):
        """Initialize the student password service"""
        self.validator = password_validation_service

    async def change_student_password(
        self,
        student_id: str,
        current_password: str,
        new_password: str,
        confirm_password: str,
        request: Optional[Request] = None
    ) -> Dict[str, Any]:
        """
        Main password change logic with comprehensive validation

        Args:
            student_id: Student identifier
            current_password: Current password for verification
            new_password: New password to set
            confirm_password: Password confirmation
            request: FastAPI request object for IP/User-Agent tracking

        Returns:
            Dictionary with success status and password strength info

        Raises:
            HTTPException: For various error conditions
        """
        # Get client information for logging
        ip_address = self._get_client_ip(request) if request else "unknown"
        user_agent = request.headers.get("user-agent", "unknown") if request else "unknown"

        # Step 1: Verify current password
        current_valid = await self.verify_current_password(student_id, current_password)
        if not current_valid:
            await self._record_password_change_attempt(
                student_id, ip_address, user_agent, success=False,
                error_message="Invalid current password"
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Current password is incorrect"
            )

        # Step 2: Validate new password requirements
        validation_valid, validation_errors = self.validator.validate_new_password(
            new_password, confirm_password
        )
        if not validation_valid:
            await self._record_password_change_attempt(
                student_id, ip_address, user_agent, success=False,
                error_message=f"Password validation failed: {'; '.join(validation_errors)}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"message": "Password validation failed", "errors": validation_errors}
            )

        # Step 3: Check new password is not same as current
        if verify_password(current_password, new_password):
            await self._record_password_change_attempt(
                student_id, ip_address, user_agent, success=False,
                error_message="New password cannot be the same as current password"
            )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="New password cannot be the same as current password"
            )

        # Step 4: Check password history (if available)
        student_collection = get_student_collection()
        student = await student_collection.find_one({"student_id": student_id})
        if not student:
            await self._record_password_change_attempt(
                student_id, ip_address, user_agent, success=False,
                error_message="Student not found"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Student not found"
            )

        # Check account status
        if student.get("account_locked", False):
            await self._record_password_change_attempt(
                student_id, ip_address, user_agent, success=False,
                error_message="Account is locked"
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Account is locked. Please contact administrator."
            )

        # Check password history (if stored)
        password_history = student.get("password_history", [])
        if password_history:
            history_valid, history_error = self.validator.validate_password_history(
                student_id, new_password, password_history
            )
            if not history_valid:
                await self._record_password_change_attempt(
                    student_id, ip_address, user_agent, success=False,
                    error_message=history_error
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=history_error
                )

        # Step 5: Hash new password and update database
        new_password_hash = get_password_hash(new_password)
        await self.update_student_password(student_id, new_password_hash)

        # Step 6: Record successful password change
        await self._record_password_change_attempt(
            student_id, ip_address, user_agent, success=True
        )

        # Step 7: Get password strength information
        strength_score, requirements_met, missing_requirements = self.validator.get_password_strength_score(new_password)

        return {
            "success": True,
            "message": "Password changed successfully",
            "password_strength": {
                "score": strength_score,
                "requirements_met": requirements_met,
                "missing_requirements": missing_requirements
            },
            "timestamp": datetime.utcnow().isoformat()
        }

    async def verify_current_password(self, student_id: str, current_password: str) -> bool:
        """
        Verify the current password matches the stored password

        Args:
            student_id: Student identifier
            current_password: Password to verify

        Returns:
            True if password matches, False otherwise
        """
        student_collection = get_student_collection()
        student = await student_collection.find_one({"student_id": student_id})

        if not student:
            return False

        stored_password_hash = student.get("password_hash")
        if not stored_password_hash:
            return False

        # Use timing-safe comparison
        try:
            return verify_password(current_password, stored_password_hash)
        except Exception:
            # Log the error for security monitoring
            return False

    async def update_student_password(self, student_id: str, new_password_hash: str) -> None:
        """
        Update student password in database with audit trail

        Args:
            student_id: Student identifier
            new_password_hash: Hashed password to store
        """
        student_collection = get_student_collection()

        # Get current student data for password history
        student = await student_collection.find_one({"student_id": student_id})
        if not student:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Student not found"
            )

        # Update password and related fields
        update_data = {
            "password_hash": new_password_hash,
            "password_changed": True,
            "password_last_changed_at": datetime.utcnow(),
            "failed_login_attempts": 0,  # Reset failed attempts on password change
            "account_locked": False,  # Unlock account if it was locked
            "account_locked_until": None,
            "updated_at": datetime.utcnow()
        }

        # Update password history (keep last 5 passwords)
        current_password_hash = student.get("password_hash")
        if current_password_hash:
            password_history = student.get("password_history", [])
            password_history.append(current_password_hash)
            # Keep only last 5 passwords
            update_data["password_history"] = password_history[-5:]

        # Update student record
        result = await student_collection.update_one(
            {"student_id": student_id},
            {"$set": update_data}
        )

        if result.matched_count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Student not found"
            )

    async def _record_password_change_attempt(
        self,
        student_id: str,
        ip_address: str,
        user_agent: str,
        success: bool,
        error_message: Optional[str] = None
    ) -> None:
        """
        Record password change attempt in authentication logs

        Args:
            student_id: Student identifier
            ip_address: Client IP address
            user_agent: Client user agent
            success: Whether the attempt was successful
            error_message: Error message if failed
        """
        try:
            auth_collection = get_student_auth_events_collection()

            auth_event = StudentAuthCreate(
                student_id=student_id,
                event_type=StudentAuthEventType.PASSWORD_CHANGE,
                ip_address=ip_address,
                user_agent=user_agent,
                success=success,
                error_message=error_message,
                timestamp=datetime.utcnow()
            )

            # Convert to dict for MongoDB insertion
            auth_data = auth_event.dict()
            auth_data["created_at"] = datetime.utcnow()

            await auth_collection.insert_one(auth_data)

        except Exception as e:
            # Log error but don't fail the password change operation
            # In production, this should be logged to monitoring system
            print(f"Failed to record password change attempt: {e}")

    def _get_client_ip(self, request: Request) -> str:
        """
        Extract client IP address from request headers

        Args:
            request: FastAPI request object

        Returns:
            Client IP address as string
        """
        # Check for forwarded headers first (proxy/load balancer)
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            # Take the first IP in the list
            return forwarded_for.split(",")[0].strip()

        # Check for real IP header
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip.strip()

        # Fall back to client IP
        return request.client.host if request.client else "unknown"

    async def get_password_change_history(
        self,
        student_id: str,
        limit: int = 10,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        Get password change history for a student

        Args:
            student_id: Student identifier
            limit: Maximum number of records to return
            offset: Number of records to skip

        Returns:
            Dictionary with password change history
        """
        auth_collection = get_student_auth_events_collection()

        # Query password change events
        pipeline = [
            {
                "$match": {
                    "student_id": student_id,
                    "event_type": StudentAuthEventType.PASSWORD_CHANGE
                }
            },
            {
                "$sort": {"timestamp": -1}
            },
            {
                "$skip": offset
            },
            {
                "$limit": limit
            },
            {
                "$project": {
                    "event_type": 1,
                    "ip_address": 1,
                    "success": 1,
                    "error_message": 1,
                    "timestamp": 1,
                    "created_at": 1,
                    "_id": 0
                }
            }
        ]

        cursor = auth_collection.aggregate(pipeline)
        events = await cursor.to_list(length=limit)

        # Get total count
        total_count = await auth_collection.count_documents({
            "student_id": student_id,
            "event_type": StudentAuthEventType.PASSWORD_CHANGE
        })

        return {
            "student_id": student_id,
            "password_changes": events,
            "total_count": total_count,
            "limit": limit,
            "offset": offset
        }

    async def reset_student_password(
        self,
        student_id: str,
        new_password: str,
        admin_user_id: str,
        request: Optional[Request] = None
    ) -> Dict[str, Any]:
        """
        Admin function to reset student password

        Args:
            student_id: Student identifier
            new_password: New password to set
            admin_user_id: ID of admin performing the reset
            request: FastAPI request object for logging

        Returns:
            Dictionary with reset result
        """
        # Validate new password
        validation_valid, validation_errors = self.validator.validate_new_password(
            new_password, new_password
        )
        if not validation_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"message": "Password validation failed", "errors": validation_errors}
            )

        # Check if student exists
        student_collection = get_student_collection()
        student = await student_collection.find_one({"student_id": student_id})
        if not student:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Student not found"
            )

        # Generate password hash
        new_password_hash = get_password_hash(new_password)

        # Update student password
        await self.update_student_password(student_id, new_password_hash)

        # Record admin password reset
        ip_address = self._get_client_ip(request) if request else "admin_system"
        user_agent = request.headers.get("user-agent", "admin_interface") if request else "admin_system"

        await self._record_password_change_attempt(
            student_id, ip_address, user_agent, success=True,
            error_message=f"Password reset by admin {admin_user_id}"
        )

        # Get password strength
        strength_score, requirements_met, missing_requirements = self.validator.get_password_strength_score(new_password)

        return {
            "success": True,
            "message": "Student password reset successfully",
            "password_strength": {
                "score": strength_score,
                "requirements_met": requirements_met,
                "missing_requirements": missing_requirements
            },
            "reset_by": admin_user_id,
            "timestamp": datetime.utcnow().isoformat()
        }

    async def generate_temporary_password(self, student_id: str) -> str:
        """
        Generate a temporary password for a student

        Args:
            student_id: Student identifier

        Returns:
            Generated temporary password
        """
        # Generate secure password
        temp_password = self.validator.generate_secure_password(length=16)
        temp_password_hash = get_password_hash(temp_password)

        # Set temporary password and mark as not changed
        student_collection = get_student_collection()
        await student_collection.update_one(
            {"student_id": student_id},
            {
                "$set": {
                    "password_hash": temp_password_hash,
                    "password_changed": False,  # Force change on next login
                    "password_last_changed_at": datetime.utcnow(),
                    "is_temporary_password": True,
                    "updated_at": datetime.utcnow()
                }
            }
        )

        return temp_password


# Global instance for use throughout the application
student_password_service = StudentPasswordService()