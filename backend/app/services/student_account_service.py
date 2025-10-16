"""
Student Account Service

Comprehensive service for automatically creating student authentication accounts
when students are added to the system. Integrates with existing student creation
and bulk import workflows.

Features:
- Automatic account creation for individual and bulk student operations
- Default password generation using format: firstname.grandfathername321
- Secure password hashing with bcrypt (12 rounds)
- Account status tracking and management
- Password change tracking and history
- Comprehensive audit logging
- Error handling and validation
- Integration with existing authentication infrastructure
"""

import secrets
import logging
from typing import Dict, List, Optional, Any, Tuple, Union
from datetime import datetime, timedelta
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorCollection
from bson import ObjectId

from ..models.student import Student, StudentCreate, StudentUpdate
from ..models.student_auth import StudentAuthCreate, StudentAuthEventType
from ..utils.auth import get_password_hash
from ..utils.student_password_validator import generate_default_password, normalize_name_for_password
from ..db import get_db

# Configure logging
logger = logging.getLogger(__name__)

# Account management constants
DEFAULT_PASSWORD_SUFFIX = "321"
PASSWORD_HISTORY_LIMIT = 5
ACCOUNT_LOCKOUT_ATTEMPTS = 5
ACCOUNT_LOCKOUT_DURATION_MINUTES = 15

# Account status constants
ACCOUNT_STATUS = {
    "ACTIVE": "Active",
    "INACTIVE": "Inactive",
    "LOCKED": "Locked",
    "SUSPENDED": "Suspended",
    "PENDING_ACTIVATION": "Pending Activation"
}


class StudentAccountService:
    """
    Comprehensive service for managing student authentication accounts.

    This service handles automatic creation of student accounts when students
    are added to the system, either individually or through bulk import.
    """

    def __init__(
        self,
        students_collection: Optional[AsyncIOMotorCollection] = None,
        auth_events_collection: Optional[AsyncIOMotorCollection] = None
    ):
        """
        Initialize the student account service

        Args:
            students_collection: MongoDB collection for student documents
            auth_events_collection: MongoDB collection for authentication events
        """
        self._students_collection = students_collection
        self._auth_events_collection = auth_events_collection

    @property
    def students_collection(self):
        """Lazy access to students collection"""
        if self._students_collection is None:
            db = get_db()
            self._students_collection = db["students"]
        return self._students_collection

    @property
    def auth_events_collection(self):
        """Lazy access to auth events collection"""
        if self._auth_events_collection is None:
            db = get_db()
            self._auth_events_collection = db["student_auth_events"]
        return self._auth_events_collection

    async def create_student_account(
        self,
        student_data: Dict[str, Any],
        user_id: str,
        force_password_change: bool = True,
        generate_default: bool = True
    ) -> Dict[str, Any]:
        """
        Create authentication account for an individual student

        Args:
            student_data: Student information dictionary
            user_id: ID of user creating the account
            force_password_change: Whether to force password change on first login
            generate_default: Whether to generate default password

        Returns:
            Dictionary with account creation result and credentials

        Raises:
            HTTPException: For various error conditions
        """
        try:
            # Validate student data
            validation_result = await self._validate_student_data(student_data)
            if not validation_result["valid"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Student data validation failed: {validation_result['error']}"
                )

            # Check if account already exists
            existing_account = await self._check_existing_account(student_data)
            if existing_account:
                logger.warning(f"Account already exists for student: {student_data.get('student_id')}")
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Student account already exists: {existing_account['student_id']}"
                )

            # Generate or use provided password
            if generate_default:
                default_password = await self.generate_default_password(student_data)
            else:
                # Use provided password or generate a secure one
                provided_password = student_data.get("password")
                if provided_password:
                    default_password = provided_password
                else:
                    default_password = self._generate_secure_password()

            # Hash password
            password_hash = get_password_hash(default_password)

            # Prepare account data
            account_data = await self._prepare_account_data(
                student_data,
                password_hash,
                user_id,
                force_password_change
            )

            # Create account in database
            result = await self.students_collection.insert_one(account_data)
            student_id = str(result.inserted_id)

            # Log account creation
            await self._log_account_event(
                student_id=student_data.get("student_id", ""),
                event_type=StudentAuthEventType.ACCOUNT_CREATED,
                user_id=user_id,
                success=True,
                details={
                    "account_id": student_id,
                    "password_generated": generate_default,
                    "force_password_change": force_password_change,
                    "creation_method": "individual"
                }
            )

            logger.info(f"Student account created successfully: {student_data.get('student_id')}")

            # Return success result with credentials (only if generating default)
            response = {
                "success": True,
                "message": "Student account created successfully",
                "student_id": student_data.get("student_id"),
                "account_id": student_id,
                "account_status": account_data.get("status", ACCOUNT_STATUS["ACTIVE"]),
                "created_at": account_data["created_at"].isoformat(),
                "password_changed_required": force_password_change
            }

            # Only include password in response if it's a default generated one
            if generate_default:
                response["default_password"] = default_password
                response["is_default_password"] = True

            return response

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error creating student account: {str(e)}")
            await self._log_account_event(
                student_id=student_data.get("student_id", ""),
                event_type=StudentAuthEventType.ACCOUNT_CREATED,
                user_id=user_id,
                success=False,
                error_message=str(e)
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to create student account: {str(e)}"
            )

    async def create_student_accounts_bulk(
        self,
        students_data: List[Dict[str, Any]],
        user_id: str,
        force_password_change: bool = True,
        generate_default: bool = True
    ) -> Dict[str, Any]:
        """
        Create authentication accounts for multiple students in bulk

        Args:
            students_data: List of student information dictionaries
            user_id: ID of user creating the accounts
            force_password_change: Whether to force password change on first login
            generate_default: Whether to generate default passwords

        Returns:
            Dictionary with bulk account creation results
        """
        results = {
            "total_students": len(students_data),
            "successful_accounts": 0,
            "failed_accounts": 0,
            "accounts_created": [],
            "errors": [],
            "bulk_operation_id": f"bulk_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{user_id[:8]}"
        }

        logger.info(f"Starting bulk student account creation for {len(students_data)} students")

        # Process each student
        for index, student_data in enumerate(students_data):
            try:
                # Create individual account
                account_result = await self.create_student_account(
                    student_data=student_data,
                    user_id=user_id,
                    force_password_change=force_password_change,
                    generate_default=generate_default
                )

                results["successful_accounts"] += 1
                results["accounts_created"].append({
                    "index": index,
                    "student_id": student_data.get("student_id"),
                    "account_id": account_result["account_id"],
                    "default_password": account_result.get("default_password"),
                    "success": True
                })

            except HTTPException as e:
                results["failed_accounts"] += 1
                error_info = {
                    "index": index,
                    "student_id": student_data.get("student_id", "unknown"),
                    "error": e.detail,
                    "success": False
                }
                results["errors"].append(error_info)
                logger.warning(f"Failed to create account for student {index}: {e.detail}")

            except Exception as e:
                results["failed_accounts"] += 1
                error_info = {
                    "index": index,
                    "student_id": student_data.get("student_id", "unknown"),
                    "error": f"Unexpected error: {str(e)}",
                    "success": False
                }
                results["errors"].append(error_info)
                logger.error(f"Unexpected error creating account for student {index}: {str(e)}")

        # Log bulk operation
        await self._log_bulk_operation_event(
            bulk_operation_id=results["bulk_operation_id"],
            user_id=user_id,
            operation_details=results
        )

        logger.info(f"Bulk student account creation completed: {results['successful_accounts']} successful, {results['failed_accounts']} failed")

        return results

    async def generate_default_password(self, student_data: Dict[str, Any]) -> str:
        """
        Generate default password using format: firstname.grandfathername321

        Args:
            student_data: Student information dictionary

        Returns:
            Generated default password
        """
        try:
            # Extract and normalize names
            first_name = normalize_name_for_password(student_data.get("first_name", ""))
            grandfather_name = normalize_name_for_password(student_data.get("grandfather_name", ""))

            # Build password prefix
            if grandfather_name:
                password_prefix = f"{first_name}.{grandfather_name}"
            else:
                password_prefix = first_name

            # Add suffix
            default_password = f"{password_prefix}{DEFAULT_PASSWORD_SUFFIX}"

            # Ensure password is not empty
            if not default_password.strip() or len(default_password.strip()) < 3:
                # Fallback to secure password if name-based generation fails
                default_password = self._generate_secure_password()

            logger.debug(f"Generated default password for student {student_data.get('student_id', 'unknown')}")
            return default_password

        except Exception as e:
            logger.error(f"Error generating default password: {str(e)}")
            # Fallback to secure password
            return self._generate_secure_password()

    def _generate_secure_password(self, length: int = 12) -> str:
        """
        Generate a secure random password

        Args:
            length: Length of the password to generate

        Returns:
            Secure random password
        """
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*"
        password = ''.join(secrets.choice(alphabet) for _ in range(length))
        return password

    async def activate_student_account(
        self,
        student_id: str,
        user_id: str,
        reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Activate a student account

        Args:
            student_id: Student identifier
            user_id: ID of user activating the account
            reason: Reason for activation

        Returns:
            Dictionary with activation result
        """
        try:
            # Find student
            student = await self.students_collection.find_one({"student_id": student_id})
            if not student:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Student not found"
                )

            # Update account status
            update_data = {
                "$set": {
                    "status": ACCOUNT_STATUS["ACTIVE"],
                    "account_locked": False,
                    "account_locked_until": None,
                    "failed_login_attempts": 0,
                    "updated_at": datetime.utcnow(),
                    "activated_by": user_id,
                    "activated_at": datetime.utcnow()
                }
            }

            result = await self.students_collection.update_one(
                {"student_id": student_id},
                update_data
            )

            if result.modified_count == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Failed to activate student account"
                )

            # Log activation
            await self._log_account_event(
                student_id=student_id,
                event_type=StudentAuthEventType.ACCOUNT_ACTIVATED,
                user_id=user_id,
                success=True,
                details={"reason": reason or "Manual activation"}
            )

            logger.info(f"Student account activated: {student_id}")

            return {
                "success": True,
                "message": "Student account activated successfully",
                "student_id": student_id,
                "account_status": ACCOUNT_STATUS["ACTIVE"],
                "activated_at": update_data["$set"]["activated_at"].isoformat()
            }

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error activating student account {student_id}: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to activate student account: {str(e)}"
            )

    async def deactivate_student_account(
        self,
        student_id: str,
        user_id: str,
        reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Deactivate a student account

        Args:
            student_id: Student identifier
            user_id: ID of user deactivating the account
            reason: Reason for deactivation

        Returns:
            Dictionary with deactivation result
        """
        try:
            # Find student
            student = await self.students_collection.find_one({"student_id": student_id})
            if not student:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Student not found"
                )

            # Update account status
            update_data = {
                "$set": {
                    "status": ACCOUNT_STATUS["INACTIVE"],
                    "updated_at": datetime.utcnow(),
                    "deactivated_by": user_id,
                    "deactivated_at": datetime.utcnow(),
                    "deactivation_reason": reason or "Manual deactivation"
                }
            }

            result = await self.students_collection.update_one(
                {"student_id": student_id},
                update_data
            )

            if result.modified_count == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Failed to deactivate student account"
                )

            # Log deactivation
            await self._log_account_event(
                student_id=student_id,
                event_type=StudentAuthEventType.ACCOUNT_DEACTIVATED,
                user_id=user_id,
                success=True,
                details={"reason": reason or "Manual deactivation"}
            )

            logger.info(f"Student account deactivated: {student_id}")

            return {
                "success": True,
                "message": "Student account deactivated successfully",
                "student_id": student_id,
                "account_status": ACCOUNT_STATUS["INACTIVE"],
                "deactivated_at": update_data["$set"]["deactivated_at"].isoformat()
            }

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error deactivating student account {student_id}: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to deactivate student account: {str(e)}"
            )

    async def reset_student_password(
        self,
        student_id: str,
        user_id: str,
        new_password: Optional[str] = None,
        force_change: bool = True
    ) -> Dict[str, Any]:
        """
        Reset student password to default or new password

        Args:
            student_id: Student identifier
            user_id: ID of user resetting the password
            new_password: New password (if None, generates default)
            force_change: Whether to force password change on next login

        Returns:
            Dictionary with password reset result
        """
        try:
            # Find student
            student = await self.students_collection.find_one({"student_id": student_id})
            if not student:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Student not found"
                )

            # Convert to Student model for password generation
            student_obj = Student(**dict(student))
            student_obj.id = str(student["_id"])

            # Generate new password if not provided
            if new_password is None:
                new_password = await self.generate_default_password(dict(student))
                is_default = True
            else:
                is_default = False

            # Hash new password
            new_password_hash = get_password_hash(new_password)

            # Get current password for history
            current_password_hash = student.get("password_hash")
            password_history = student.get("password_history", [])

            # Update password history (keep last 5)
            if current_password_hash:
                password_history.append(current_password_hash)
                password_history = password_history[-PASSWORD_HISTORY_LIMIT:]

            # Update student record
            update_data = {
                "$set": {
                    "password_hash": new_password_hash,
                    "password_changed": not force_change,
                    "password_last_changed_at": datetime.utcnow(),
                    "password_history": password_history,
                    "failed_login_attempts": 0,  # Reset failed attempts
                    "account_locked": False,  # Unlock account if locked
                    "account_locked_until": None,
                    "password_reset_by": user_id,
                    "password_reset_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow()
                }
            }

            result = await self.students_collection.update_one(
                {"student_id": student_id},
                update_data
            )

            if result.modified_count == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Failed to reset student password"
                )

            # Log password reset
            await self._log_account_event(
                student_id=student_id,
                event_type=StudentAuthEventType.PASSWORD_RESET,
                user_id=user_id,
                success=True,
                details={
                    "is_default_password": is_default,
                    "force_change": force_change,
                    "reset_method": "admin_reset"
                }
            )

            logger.info(f"Student password reset: {student_id}")

            return {
                "success": True,
                "message": "Student password reset successfully",
                "student_id": student_id,
                "new_password": new_password,
                "is_default_password": is_default,
                "password_change_required": force_change,
                "reset_at": update_data["$set"]["password_reset_at"].isoformat()
            }

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error resetting student password {student_id}: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to reset student password: {str(e)}"
            )

    async def get_student_account_status(self, student_id: str) -> Dict[str, Any]:
        """
        Get comprehensive account status for a student

        Args:
            student_id: Student identifier

        Returns:
            Dictionary with detailed account status
        """
        try:
            # Find student
            student = await self.students_collection.find_one({"student_id": student_id})
            if not student:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Student not found"
                )

            # Get account status
            account_locked = student.get("account_locked", False)
            failed_login_attempts = student.get("failed_login_attempts", 0)
            account_locked_until = student.get("account_locked_until")
            password_changed = student.get("password_changed", False)
            password_last_changed_at = student.get("password_last_changed_at")
            password_history = student.get("password_history", [])

            # Check if account is currently locked
            is_locked = False
            if account_locked and account_locked_until:
                is_locked = datetime.utcnow() < account_locked_until
            else:
                is_locked = account_locked

            return {
                "student_id": student_id,
                "account_status": student.get("status", ACCOUNT_STATUS["ACTIVE"]),
                "is_locked": is_locked,
                "failed_login_attempts": failed_login_attempts,
                "account_locked_until": account_locked_until.isoformat() if account_locked_until else None,
                "password_changed": password_changed,
                "password_last_changed_at": password_last_changed_at.isoformat() if password_last_changed_at else None,
                "password_history_count": len(password_history),
                "last_login_at": student.get("last_login_at").isoformat() if student.get("last_login_at") else None,
                "created_at": student.get("created_at").isoformat() if student.get("created_at") else None,
                "updated_at": student.get("updated_at").isoformat() if student.get("updated_at") else None,
                "has_password_hash": bool(student.get("password_hash")),
                "login_method": student.get("login_method", "student_id")
            }

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error getting student account status {student_id}: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to get student account status: {str(e)}"
            )

    # Private helper methods

    async def _validate_student_data(self, student_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate student data for account creation

        Args:
            student_data: Student information dictionary

        Returns:
            Dictionary with validation result
        """
        required_fields = ["student_id", "first_name"]

        for field in required_fields:
            if not student_data.get(field, "").strip():
                return {
                    "valid": False,
                    "error": f"Required field missing: {field}"
                }

        # Validate student_id format
        student_id = student_data.get("student_id", "").strip()
        if len(student_id) < 3:
            return {
                "valid": False,
                "error": "Student ID must be at least 3 characters long"
            }

        return {"valid": True}

    async def _check_existing_account(self, student_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Check if student account already exists

        Args:
            student_data: Student information dictionary

        Returns:
            Existing account data or None
        """
        student_id = student_data.get("student_id", "").strip()

        existing = await self.students_collection.find_one({"student_id": student_id})
        if existing:
            return {
                "student_id": existing.get("student_id"),
                "account_id": str(existing.get("_id")),
                "status": existing.get("status", "Unknown"),
                "created_at": existing.get("created_at")
            }

        return None

    async def _prepare_account_data(
        self,
        student_data: Dict[str, Any],
        password_hash: str,
        user_id: str,
        force_password_change: bool
    ) -> Dict[str, Any]:
        """
        Prepare account data for database insertion

        Args:
            student_data: Student information dictionary
            password_hash: Hashed password
            user_id: ID of user creating the account
            force_password_change: Whether to force password change on first login

        Returns:
            Prepared account data dictionary
        """
        now = datetime.utcnow()

        account_data = {
            "student_id": student_data.get("student_id", "").strip(),
            "first_name": student_data.get("first_name", "").strip(),
            "last_name": student_data.get("last_name", "").strip(),
            "father_name": student_data.get("father_name", "").strip(),
            "grandfather_name": student_data.get("grandfather_name", "").strip(),
            "mother_name": student_data.get("mother_name", "").strip(),
            "grade_level": student_data.get("grade_level", "").strip(),
            "branch_id": student_data.get("branch_id", "").strip(),
            "email": student_data.get("email", "").strip() or None,
            "phone": student_data.get("phone", "").strip() or None,
            "status": student_data.get("status", ACCOUNT_STATUS["ACTIVE"]),

            # Authentication fields
            "password_hash": password_hash,
            "password_changed": not force_password_change,
            "password_last_changed_at": now,
            "password_history": [],
            "login_method": "student_id",

            # Account management fields
            "account_locked": False,
            "account_locked_until": None,
            "failed_login_attempts": 0,
            "last_login_at": None,

            # Audit fields
            "created_at": now,
            "updated_at": now,
            "created_by": user_id,
            "account_created_at": now,
            "account_created_by": user_id
        }

        # Add optional fields if present
        optional_fields = [
            "date_of_birth", "gender", "class_id", "address",
            "emergency_contact_name", "emergency_contact_phone",
            "photo_url", "current_class", "current_section"
        ]

        for field in optional_fields:
            if field in student_data and student_data[field]:
                account_data[field] = student_data[field]

        return account_data

    async def _log_account_event(
        self,
        student_id: str,
        event_type: StudentAuthEventType,
        user_id: str,
        success: bool,
        details: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None
    ) -> None:
        """
        Log account-related events for audit trail

        Args:
            student_id: Student identifier
            event_type: Type of event
            user_id: ID of user performing the action
            success: Whether the operation was successful
            details: Additional event details
            error_message: Error message if operation failed
        """
        try:
            auth_event = StudentAuthCreate(
                student_id=student_id,
                event_type=event_type,
                ip_address="system",
                user_agent="student_account_service",
                success=success,
                error_message=error_message,
                timestamp=datetime.utcnow(),
                session_id=None,
                user_id=user_id
            )

            # Add details to the event
            event_data = auth_event.dict()
            if details:
                event_data["details"] = details

            await self.auth_events_collection.insert_one(event_data)

        except Exception as e:
            logger.error(f"Failed to log account event: {str(e)}")
            # Don't raise exception - logging failure shouldn't break the main operation

    async def _log_bulk_operation_event(
        self,
        bulk_operation_id: str,
        user_id: str,
        operation_details: Dict[str, Any]
    ) -> None:
        """
        Log bulk operation events for audit trail

        Args:
            bulk_operation_id: Unique identifier for the bulk operation
            user_id: ID of user performing the operation
            operation_details: Details of the bulk operation
        """
        try:
            event_data = {
                "bulk_operation_id": bulk_operation_id,
                "event_type": "bulk_account_creation",
                "user_id": user_id,
                "ip_address": "system",
                "user_agent": "student_account_service",
                "timestamp": datetime.utcnow(),
                "operation_details": operation_details,
                "success": operation_details["failed_accounts"] == 0
            }

            await self.auth_events_collection.insert_one(event_data)

        except Exception as e:
            logger.error(f"Failed to log bulk operation event: {str(e)}")


# Global instance for use throughout the application
def get_student_account_service():
    """Get student account service instance"""
    return StudentAccountService()

# Create a global instance for use in services that need it
student_account_service = None