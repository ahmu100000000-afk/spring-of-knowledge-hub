"""
Student Password Reset Service

Service for handling bulk and individual student password resets to default format.
Integrates with student authentication and password services.
"""

from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
from fastapi import HTTPException, status, Request
from bson import ObjectId
import asyncio

from ..db import get_student_collection, get_student_auth_events_collection
from ..utils.auth import get_password_hash
from ..models.student import Student
from ..models.student_auth import StudentAuthCreate, StudentAuthEventType
from ..services.student_password_service import student_password_service
from ..utils.default_password_detector import DefaultPasswordDetector


class StudentPasswordResetService:
    """Service for managing student password reset operations"""

    def __init__(self):
        """Initialize the student password reset service"""
        self.password_detector = DefaultPasswordDetector()

    async def reset_student_to_default_password(
        self,
        student_id: str,
        admin_user_id: str,
        request: Optional[Request] = None,
        force_reset: bool = False
    ) -> Dict[str, Any]:
        """
        Reset a single student's password to default format

        Args:
            student_id: Student identifier
            admin_user_id: ID of admin performing the reset
            request: FastAPI request object for logging
            force_reset: Force reset even if password is already default

        Returns:
            Dictionary with reset result

        Raises:
            HTTPException: For various error conditions
        """
        # Get student information
        student_collection = get_student_collection()
        student = await student_collection.find_one({"student_id": student_id})

        if not student:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Student with ID '{student_id}' not found"
            )

        # Convert to Student model
        student_data = dict(student)
        student_data["id"] = str(student["_id"])
        student_obj = Student(**student_data)

        # Check if password is already default (unless force reset)
        if not force_reset and student_obj.password_hash:
            # Check if current password is already default
            try:
                # We can't verify without plaintext, so we'll assume it needs reset if admin requests
                pass
            except Exception:
                # Continue with reset if verification fails
                pass

        # Generate default password
        default_password = self._generate_default_password(student_obj)
        default_password_hash = get_password_hash(default_password)

        # Update student password
        await self._update_student_password_to_default(
            student_id,
            default_password_hash,
            admin_user_id
        )

        # Record password reset event
        ip_address = self._get_client_ip(request) if request else "admin_system"
        user_agent = request.headers.get("user-agent", "admin_interface") if request else "admin_system"

        await self._record_password_reset_event(
            student_id, ip_address, user_agent, admin_user_id, default_password
        )

        return {
            "success": True,
            "message": f"Student {student_id}'s password has been reset to default format",
            "student_id": student_id,
            "student_name": f"{student_obj.first_name} {student_obj.last_name or ''}".strip(),
            "default_password": default_password,
            "reset_by": admin_user_id,
            "requires_change": True,
            "timestamp": datetime.utcnow().isoformat()
        }

    async def bulk_reset_students_to_default(
        self,
        student_ids: List[str],
        admin_user_id: str,
        request: Optional[Request] = None,
        filter_options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Reset multiple students' passwords to default format

        Args:
            student_ids: List of student identifiers (if empty, uses filter_options)
            admin_user_id: ID of admin performing the reset
            request: FastAPI request object for logging
            filter_options: Filter criteria for bulk reset (grade_level, branch_id, etc.)

        Returns:
            Dictionary with bulk reset results

        Raises:
            HTTPException: For various error conditions
        """
        student_collection = get_student_collection()

        # Build query based on provided IDs or filter options
        query = {}
        if student_ids:
            query["student_id"] = {"$in": student_ids}
        elif filter_options:
            # Apply filter options
            if filter_options.get("grade_level"):
                query["grade_level"] = filter_options["grade_level"]
            if filter_options.get("branch_id"):
                query["branch_id"] = filter_options["branch_id"]
            if filter_options.get("status"):
                query["status"] = filter_options["status"]
            if filter_options.get("class_id"):
                query["class_id"] = filter_options["class_id"]
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Either student_ids or filter_options must be provided"
            )

        # Find matching students
        students = await student_collection.find(query).to_list(None)

        if not students:
            return {
                "success": True,
                "message": "No students found matching the criteria",
                "total_students": 0,
                "successful_resets": 0,
                "failed_resets": 0,
                "reset_details": []
            }

        # Process each student
        successful_resets = []
        failed_resets = []

        for student in students:
            try:
                student_id = student["student_id"]
                student_data = dict(student)
                student_data["id"] = str(student["_id"])
                student_obj = Student(**student_data)

                # Generate default password
                default_password = self._generate_default_password(student_obj)
                default_password_hash = get_password_hash(default_password)

                # Update password
                await self._update_student_password_to_default(
                    student_id,
                    default_password_hash,
                    admin_user_id
                )

                successful_resets.append({
                    "student_id": student_id,
                    "student_name": f"{student_obj.first_name} {student_obj.last_name or ''}".strip(),
                    "default_password": default_password,
                    "grade_level": student_obj.grade_level,
                    "status": "success"
                })

            except Exception as e:
                failed_resets.append({
                    "student_id": student.get("student_id", "unknown"),
                    "error": str(e),
                    "status": "failed"
                })

        # Record bulk reset event
        ip_address = self._get_client_ip(request) if request else "admin_system"
        user_agent = request.headers.get("user-agent", "admin_interface") if request else "admin_system"

        await self._record_bulk_password_reset_event(
            ip_address, user_agent, admin_user_id,
            len(successful_resets), len(failed_resets),
            filter_options or {"student_ids": student_ids}
        )

        return {
            "success": True,
            "message": f"Bulk password reset completed. Successfully reset {len(successful_resets)} out of {len(students)} students.",
            "total_students": len(students),
            "successful_resets": len(successful_resets),
            "failed_resets": len(failed_resets),
            "reset_details": successful_resets + failed_resets,
            "reset_by": admin_user_id,
            "timestamp": datetime.utcnow().isoformat()
        }

    async def get_default_password_preview(
        self,
        student_id: str
    ) -> Dict[str, Any]:
        """
        Preview what the default password would be for a student without actually resetting it

        Args:
            student_id: Student identifier

        Returns:
            Dictionary with default password preview

        Raises:
            HTTPException: For various error conditions
        """
        # Get student information
        student_collection = get_student_collection()
        student = await student_collection.find_one({"student_id": student_id})

        if not student:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Student with ID '{student_id}' not found"
            )

        # Convert to Student model
        student_data = dict(student)
        student_data["id"] = str(student["_id"])
        student_obj = Student(**student_data)

        # Generate default password preview
        default_password = self._generate_default_password(student_obj)

        # Check current status
        current_status = {
            "has_password": bool(student_obj.password_hash),
            "password_changed": student_obj.password_changed,
            "account_locked": student_obj.account_locked,
            "last_login": student_obj.last_login_at.isoformat() if student_obj.last_login_at else None
        }

        return {
            "success": True,
            "student_id": student_id,
            "student_name": f"{student_obj.first_name} {student_obj.last_name or ''}".strip(),
            "default_password": default_password,
            "password_format": self._get_password_format_description(student_obj),
            "current_status": current_status,
            "timestamp": datetime.utcnow().isoformat()
        }

    async def get_bulk_reset_summary(
        self,
        filter_options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Get summary of what would be affected by a bulk reset operation

        Args:
            filter_options: Filter criteria for summary

        Returns:
            Dictionary with bulk reset summary
        """
        student_collection = get_student_collection()

        # Build query based on filter options
        query = {}
        if filter_options:
            if filter_options.get("grade_level"):
                query["grade_level"] = filter_options["grade_level"]
            if filter_options.get("branch_id"):
                query["branch_id"] = filter_options["branch_id"]
            if filter_options.get("status"):
                query["status"] = filter_options["status"]
            if filter_options.get("class_id"):
                query["class_id"] = filter_options["class_id"]

        # Get matching students
        students = await student_collection.find(query).to_list(None)

        # Analyze current status
        status_summary = {
            "total_students": len(students),
            "has_password": 0,
            "password_changed": 0,
            "account_locked": 0,
            "by_grade_level": {},
            "by_status": {}
        }

        for student in students:
            if student.get("password_hash"):
                status_summary["has_password"] += 1
            if student.get("password_changed", False):
                status_summary["password_changed"] += 1
            if student.get("account_locked", False):
                status_summary["account_locked"] += 1

            # Count by grade level
            grade = student.get("grade_level", "unknown")
            status_summary["by_grade_level"][grade] = status_summary["by_grade_level"].get(grade, 0) + 1

            # Count by status
            status = student.get("status", "unknown")
            status_summary["by_status"][status] = status_summary["by_status"].get(status, 0) + 1

        return {
            "success": True,
            "summary": status_summary,
            "filter_options": filter_options or {},
            "timestamp": datetime.utcnow().isoformat()
        }

    def _generate_default_password(self, student: Student) -> str:
        """
        Generate default password for a student using the established format

        Args:
            student: Student object

        Returns:
            Default password in format: firstname.grandfathername321
        """
        # Use the existing password detector to generate the pattern
        default_password = self.password_detector.generate_default_password_pattern(student)

        if default_password:
            return default_password

        # Fallback generation
        first_name = self.password_detector.normalize_name_for_password(student.first_name or "")
        grandfather_name = None

        if student.grandfather_name:
            grandfather_name = self.password_detector.normalize_name_for_password(student.grandfather_name)
        elif student.last_name:
            grandfather_name = self.password_detector.normalize_name_for_password(student.last_name)

        if grandfather_name:
            return f"{first_name}.{grandfather_name}321"
        else:
            return f"{first_name}321"

    def _get_password_format_description(self, student: Student) -> str:
        """
        Get description of the password format for a student

        Args:
            student: Student object

        Returns:
            Description of password format
        """
        first_name, grandfather_name = self.password_detector.extract_name_components(student)

        if grandfather_name:
            return f"{first_name.lower()}.{grandfather_name.lower()}321"
        else:
            return f"{first_name.lower()}321"

    async def _update_student_password_to_default(
        self,
        student_id: str,
        default_password_hash: str,
        admin_user_id: str
    ) -> None:
        """
        Update student password to default and mark for change

        Args:
            student_id: Student identifier
            default_password_hash: Hashed default password
            admin_user_id: ID of admin performing reset
        """
        student_collection = get_student_collection()

        # Get current student for password history
        student = await student_collection.find_one({"student_id": student_id})

        # Update password and related fields
        update_data = {
            "password_hash": default_password_hash,
            "password_changed": False,  # Force change on next login
            "password_last_changed_at": datetime.utcnow(),
            "failed_login_attempts": 0,  # Reset failed attempts
            "account_locked": False,  # Unlock account if it was locked
            "account_locked_until": None,
            "is_temporary_password": False,
            "password_reset_by": admin_user_id,
            "password_reset_at": datetime.utcnow(),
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
        await student_collection.update_one(
            {"student_id": student_id},
            {"$set": update_data}
        )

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

    async def _record_password_reset_event(
        self,
        student_id: str,
        ip_address: str,
        user_agent: str,
        admin_user_id: str,
        default_password: str
    ) -> None:
        """
        Record individual password reset event

        Args:
            student_id: Student identifier
            ip_address: Client IP address
            user_agent: Client user agent
            admin_user_id: ID of admin performing reset
            default_password: New default password (for logging only)
        """
        try:
            auth_collection = get_student_auth_events_collection()

            auth_event = StudentAuthCreate(
                student_id=student_id,
                event_type=StudentAuthEventType.PASSWORD_RESET,
                ip_address=ip_address,
                user_agent=user_agent,
                success=True,
                error_message=f"Password reset to default by admin {admin_user_id}",
                timestamp=datetime.utcnow()
            )

            # Convert to dict for MongoDB insertion
            auth_data = auth_event.dict()
            auth_data["created_at"] = datetime.utcnow()
            auth_data["admin_user_id"] = admin_user_id
            auth_data["default_password_preview"] = default_password[:3] + "***"  # Only log preview for security

            await auth_collection.insert_one(auth_data)

        except Exception as e:
            # Log error but don't fail the operation
            print(f"Failed to record password reset event: {e}")

    async def _record_bulk_password_reset_event(
        self,
        ip_address: str,
        user_agent: str,
        admin_user_id: str,
        successful_count: int,
        failed_count: int,
        filter_criteria: Dict[str, Any]
    ) -> None:
        """
        Record bulk password reset event

        Args:
            ip_address: Client IP address
            user_agent: Client user agent
            admin_user_id: ID of admin performing reset
            successful_count: Number of successful resets
            failed_count: Number of failed resets
            filter_criteria: Criteria used for filtering students
        """
        try:
            auth_collection = get_student_auth_events_collection()

            auth_data = {
                "student_id": "bulk_operation",
                "event_type": "bulk_password_reset",
                "ip_address": ip_address,
                "user_agent": user_agent,
                "success": successful_count > 0,
                "admin_user_id": admin_user_id,
                "successful_resets": successful_count,
                "failed_resets": failed_count,
                "filter_criteria": filter_criteria,
                "timestamp": datetime.utcnow(),
                "created_at": datetime.utcnow()
            }

            await auth_collection.insert_one(auth_data)

        except Exception as e:
            # Log error but don't fail the operation
            print(f"Failed to record bulk password reset event: {e}")


# Global instance for use throughout the application
student_password_reset_service = StudentPasswordResetService()