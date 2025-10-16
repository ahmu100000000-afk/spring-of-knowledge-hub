"""
Student authentication service with login, lockout, and session management
"""
import secrets
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Tuple
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorCollection
from bson import ObjectId

from ..models.student import Student
from ..models.student_auth import StudentAuthCreate, StudentAuthEventType
from ..utils.auth import verify_password, create_access_token
from ..utils.student_password_validator import detect_default_password
from ..services.rbac_service import RBACService
from ..db import db


# Account lockout configuration
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 15
LOCKOUT_DURATION_SECONDS = LOCKOUT_DURATION_MINUTES * 60


class StudentAuthService:
    """Service for handling student authentication operations"""

    def __init__(self, students_collection: AsyncIOMotorCollection, auth_events_collection: AsyncIOMotorCollection, database=None):
        self.students_collection = students_collection
        self.auth_events_collection = auth_events_collection
        # Use passed database or fall back to global db
        self.db = database if database is not None else db
        self.rbac_service = RBACService(self.db) if self.db is not None else None

    async def authenticate_student(
        self,
        student_id: str,
        password: str,
        ip_address: str,
        user_agent: str = None
    ) -> Dict[str, Any]:
        """
        Authenticate a student with student_id and password

        Args:
            student_id: Student's unique identifier
            password: Plain text password
            ip_address: Client IP address
            user_agent: Browser/device information

        Returns:
            Dictionary with authentication result and session data

        Raises:
            HTTPException: For authentication errors
        """
        # Find student by student_id
        student = await self.students_collection.find_one({"student_id": student_id})
        if not student:
            # Log failed attempt for non-existent student (prevents timing attacks)
            await self._log_auth_event(
                student_id=student_id,
                event_type=StudentAuthEventType.FAILED_LOGIN,
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                error_message="Student not found"
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid student ID or password"
            )

        # Convert to Student model
        student_data = dict(student)
        student_data["id"] = str(student["_id"])
        student_obj = Student(**student_data)

        # Check if student account is active
        if student_obj.status != "Active":
            await self._log_auth_event(
                student_id=student_id,
                event_type=StudentAuthEventType.FAILED_LOGIN,
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                error_message="Student account is not active"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Student account is not active"
            )

        # Check account lockout status
        if await self._is_account_locked(student_obj):
            await self._log_auth_event(
                student_id=student_id,
                event_type=StudentAuthEventType.FAILED_LOGIN,
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                error_message="Account is locked"
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Account locked due to too many failed login attempts. Try again in {LOCKOUT_DURATION_MINUTES} minutes."
            )

        # Verify password
        if not student_obj.password_hash:
            await self._log_auth_event(
                student_id=student_id,
                event_type=StudentAuthEventType.FAILED_LOGIN,
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                error_message="No password set for student"
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid student ID or password"
            )

        password_valid = verify_password(password, student_obj.password_hash)

        if not password_valid:
            # Handle failed login
            await self.update_student_login(
                student_id=student_id,
                success=False,
                ip_address=ip_address,
                user_agent=user_agent
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid student ID or password"
            )

        # Check if using default password
        is_default_password = detect_default_password(student_obj, password)

        # Fetch student permissions from RBAC
        permissions = []
        if self.rbac_service is not None:
            try:
                user_perms = await self.rbac_service.get_user_permissions(
                    user_id=str(student_obj.id),
                    branch_id=student_obj.branch_id
                )
                permissions = user_perms.permissions
                print(f"✅ Fetched {len(permissions)} permissions for student {student_id}")
            except Exception as e:
                import traceback
                print(f"⚠️ Failed to fetch permissions for student {student_id}: {e}")
                print(f"⚠️ Traceback: {traceback.format_exc()}")
                # Continue without permissions rather than failing
        else:
            print(f"⚠️ RBAC service not available for student {student_id}")

        # Create session and update login tracking
        session_data = await self.create_student_session(student_obj)
        await self.update_student_login(
            student_id=student_id,
            success=True,
            ip_address=ip_address,
            user_agent=user_agent
        )

        return {
            "success": True,
            "requires_password_change": is_default_password,
            "access_token": session_data["access_token"],
            "token_type": "bearer",
            "expires_in": session_data["expires_in"],
            "student": {
                "id": str(student_obj.id),
                "student_id": student_obj.student_id,
                "full_name": f"{student_obj.first_name} {student_obj.last_name or ''}".strip(),
                "email": student_obj.email,
                "first_name": student_obj.first_name,
                "last_name": student_obj.last_name,
                "grade_level": student_obj.grade_level,
                "status": student_obj.status,
                "role": "student",
                "permissions": permissions
            }
        }

    async def create_student_session(self, student: Student) -> Dict[str, Any]:
        """
        Create a JWT session for the authenticated student

        Args:
            student: Authenticated student object

        Returns:
            Dictionary with session data
        """
        # Generate session ID for tracking
        session_id = secrets.token_urlsafe(32)

        # Create JWT token with student-specific claims
        access_token = create_access_token(data={
            "sub": str(student.id),
            "student_id": student.student_id,
            "email": student.email,
            "role": "student",
            "login_method": "student_id",
            "session_id": session_id,
            "full_name": f"{student.first_name} {student.last_name or ''}".strip(),
            "branch_id": student.branch_id
        })

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": 24 * 60 * 60,  # 24 hours
            "session_id": session_id
        }

    async def update_student_login(
        self,
        student_id: str,
        success: bool,
        ip_address: str,
        user_agent: str = None
    ) -> None:
        """
        Update student login tracking and handle lockout logic

        Args:
            student_id: Student identifier
            success: Whether login was successful
            ip_address: Client IP address
            user_agent: Browser/device information
        """
        now = datetime.utcnow()

        if success:
            # Reset failed attempts and update last login
            await self.students_collection.update_one(
                {"student_id": student_id},
                {
                    "$set": {
                        "last_login_at": now,
                        "failed_login_attempts": 0,
                        "account_locked": False,
                        "account_locked_until": None,
                        "updated_at": now
                    }
                }
            )

            # Log successful login
            await self._log_auth_event(
                student_id=student_id,
                event_type=StudentAuthEventType.LOGIN,
                ip_address=ip_address,
                user_agent=user_agent,
                success=True
            )
        else:
            # Increment failed attempts and check for lockout
            student = await self.students_collection.find_one({"student_id": student_id})
            if student:
                failed_attempts = student.get("failed_login_attempts", 0) + 1

                update_data = {
                    "$set": {
                        "failed_login_attempts": failed_attempts,
                        "updated_at": now
                    }
                }

                # Check if account should be locked
                if failed_attempts >= MAX_LOGIN_ATTEMPTS:
                    lockout_until = now + timedelta(seconds=LOCKOUT_DURATION_SECONDS)
                    update_data["$set"].update({
                        "account_locked": True,
                        "account_locked_until": lockout_until
                    })

                    # Log account lock
                    await self._log_auth_event(
                        student_id=student_id,
                        event_type=StudentAuthEventType.ACCOUNT_LOCKED,
                        ip_address=ip_address,
                        user_agent=user_agent,
                        success=True
                    )

                await self.students_collection.update_one(
                    {"student_id": student_id},
                    update_data
                )

            # Log failed login
            await self._log_auth_event(
                student_id=student_id,
                event_type=StudentAuthEventType.FAILED_LOGIN,
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                error_message="Invalid password"
            )

    async def lock_student_account(
        self,
        student_id: str,
        duration_minutes: int = LOCKOUT_DURATION_MINUTES,
        reason: str = "Manual lock"
    ) -> bool:
        """
        Lock a student account manually

        Args:
            student_id: Student identifier
            duration_minutes: Lock duration in minutes
            reason: Reason for locking

        Returns:
            True if successful, False otherwise
        """
        lockout_until = datetime.utcnow() + timedelta(minutes=duration_minutes)

        result = await self.students_collection.update_one(
            {"student_id": student_id},
            {
                "$set": {
                    "account_locked": True,
                    "account_locked_until": lockout_until,
                    "updated_at": datetime.utcnow()
                }
            }
        )

        if result.modified_count > 0:
            # Log account lock event
            await self._log_auth_event(
                student_id=student_id,
                event_type=StudentAuthEventType.ACCOUNT_LOCKED,
                ip_address="system",
                user_agent="system",
                success=True,
                error_message=f"Manual lock: {reason}"
            )
            return True

        return False

    async def unlock_student_account(self, student_id: str) -> bool:
        """
        Unlock a student account

        Args:
            student_id: Student identifier

        Returns:
            True if successful, False otherwise
        """
        result = await self.students_collection.update_one(
            {"student_id": student_id},
            {
                "$set": {
                    "account_locked": False,
                    "account_locked_until": None,
                    "failed_login_attempts": 0,
                    "updated_at": datetime.utcnow()
                }
            }
        )

        if result.modified_count > 0:
            # Log account unlock event
            await self._log_auth_event(
                student_id=student_id,
                event_type=StudentAuthEventType.ACCOUNT_UNLOCKED,
                ip_address="system",
                user_agent="system",
                success=True
            )
            return True

        return False

    async def get_student_account_status(self, student_id: str) -> Dict[str, Any]:
        """
        Get current account status for a student

        Args:
            student_id: Student identifier

        Returns:
            Dictionary with account status information
        """
        student = await self.students_collection.find_one({"student_id": student_id})
        if not student:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Student not found"
            )

        student_data = dict(student)
        student_data["id"] = str(student["_id"])
        student_obj = Student(**student_data)
        is_locked = await self._is_account_locked(student_obj)

        return {
            "student_id": student_id,
            "is_locked": is_locked,
            "failed_login_attempts": student_obj.failed_login_attempts,
            "last_login_at": student_obj.last_login_at,
            "account_locked_until": student_obj.account_locked_until if is_locked else None,
            "status": student_obj.status,
            "password_changed": student_obj.password_changed
        }

    async def _is_account_locked(self, student: Student) -> bool:
        """
        Check if student account is currently locked

        Args:
            student: Student object

        Returns:
            True if account is locked, False otherwise
        """
        if not student.account_locked:
            return False

        if student.account_locked_until:
            # Check if lockout has expired
            if datetime.utcnow() > student.account_locked_until:
                # Auto-unlock the account
                await self.students_collection.update_one(
                    {"student_id": student.student_id},
                    {
                        "$set": {
                            "account_locked": False,
                            "account_locked_until": None,
                            "updated_at": datetime.utcnow()
                        }
                    }
                )
                return False

        return student.account_locked

    async def _log_auth_event(
        self,
        student_id: str,
        event_type: StudentAuthEventType,
        ip_address: str,
        user_agent: str = None,
        success: bool = True,
        error_message: str = None,
        session_id: str = None
    ) -> None:
        """
        Log authentication events for audit trail

        Args:
            student_id: Student identifier
            event_type: Type of authentication event
            ip_address: Client IP address
            user_agent: Browser/device information
            success: Whether the event was successful
            error_message: Error details if event failed
            session_id: Session identifier for tracking
        """
        auth_event = StudentAuthCreate(
            student_id=student_id,
            event_type=event_type,
            ip_address=ip_address,
            user_agent=user_agent,
            success=success,
            error_message=error_message,
            session_id=session_id,
            timestamp=datetime.utcnow()
        )

        await self.auth_events_collection.insert_one(auth_event.dict())