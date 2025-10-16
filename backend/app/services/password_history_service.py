"""
Password history service for preventing password reuse and tracking changes.
"""

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from motor.motor_async import AsyncIOMotorDatabase
from bson import ObjectId

from ..models.password import (
    PasswordHistoryEntry,
    PasswordValidationResult,
    PasswordStrength,
    PasswordSecurityEvent
)
from ..utils.password_validator import PasswordValidator, PasswordPolicyConfig


class PasswordHistoryService:
    """
    Service for managing password history and preventing reuse.
    """

    def __init__(self, db: AsyncIOMotorDatabase, policy_config: Optional[PasswordPolicyConfig] = None):
        """
        Initialize password history service.

        Args:
            db: MongoDB database instance
            policy_config: Password policy configuration
        """
        self.db = db
        self.collection = db.password_history
        self.policy = policy_config or PasswordPolicyConfig()
        self.validator = PasswordValidator(self.policy)

    async def add_to_password_history(
        self,
        student_id: str,
        password_hash: str,
        password_strength: Optional[PasswordStrength] = None,
        is_default_password: bool = False,
        change_reason: Optional[str] = None
    ) -> str:
        """
        Add a password to the student's password history.

        Args:
            student_id: Student ID
            password_hash: Hashed password
            password_strength: Password strength assessment
            is_default_password: Whether this is a default password
            change_reason: Reason for password change

        Returns:
            ID of the created history entry
        """
        # Create history entry
        entry = PasswordHistoryEntry(
            student_id=student_id,
            password_hash=password_hash,
            password_strength=password_strength,
            is_default_password=is_default_password,
            change_reason=change_reason
        )

        # Insert into database
        result = await self.collection.insert_one(entry.dict())
        entry_id = str(result.inserted_id)

        # Clean up old passwords if needed
        await self.cleanup_old_passwords(student_id, self.policy.password_history_count)

        return entry_id

    async def check_password_history(self, student_id: str, new_password: str) -> bool:
        """
        Check if new password has been used before.

        Args:
            student_id: Student ID
            new_password: New password to check

        Returns:
            True if password is not in history (safe to use)
        """
        if not self.policy.prevent_password_reuse:
            return True

        # Hash the new password for comparison
        new_password_hash = self._hash_password(new_password)

        # Get recent password history
        history = await self.get_password_history(student_id, self.policy.password_history_count)

        # Check against each historical password
        for entry in history:
            if self._compare_password_hashes(new_password_hash, entry.password_hash):
                return False  # Password has been used before

        return True  # Password is not in history

    async def is_password_reused(self, student_id: str, new_password: str) -> bool:
        """
        Check if password is being reused (opposite of check_password_history).

        Args:
            student_id: Student ID
            new_password: New password to check

        Returns:
            True if password is being reused
        """
        return not await self.check_password_history(student_id, new_password)

    async def get_password_history(
        self,
        student_id: str,
        limit: Optional[int] = None,
        include_password_hashes: bool = False
    ) -> List[PasswordHistoryEntry]:
        """
        Get password history for a student.

        Args:
            student_id: Student ID
            limit: Maximum number of entries to return
            include_password_hashes: Whether to include password hashes in results

        Returns:
            List of password history entries
        """
        query = {"student_id": student_id}
        cursor = self.collection.find(query).sort("created_at", -1)

        if limit:
            cursor = cursor.limit(limit)

        entries = []
        async for doc in cursor:
            # Convert ObjectId to string
            doc["id"] = str(doc.pop("_id", None))

            # Remove password hash if not requested
            if not include_password_hashes:
                doc.pop("password_hash", None)

            # Parse datetime fields
            if "created_at" in doc and isinstance(doc["created_at"], datetime):
                pass  # Already datetime object

            entries.append(PasswordHistoryEntry(**doc))

        return entries

    async def cleanup_old_passwords(self, student_id: str, keep_count: int) -> int:
        """
        Remove old password entries, keeping only the most recent ones.

        Args:
            student_id: Student ID
            keep_count: Number of recent passwords to keep

        Returns:
            Number of entries removed
        """
        if keep_count <= 0:
            return 0

        # Get all passwords for the student, sorted by creation date
        cursor = self.collection.find(
            {"student_id": student_id}
        ).sort("created_at", -1)

        all_entries = []
        async for doc in cursor:
            all_entries.append(doc)

        # If we have more entries than we want to keep, remove the oldest
        if len(all_entries) > keep_count:
            entries_to_remove = all_entries[keep_count:]
            ids_to_remove = [doc["_id"] for doc in entries_to_remove]

            result = await self.collection.delete_many({
                "_id": {"$in": ids_to_remove}
            })

            return result.deleted_count

        return 0

    async def get_password_change_frequency(self, student_id: str, days: int = 30) -> Dict[str, Any]:
        """
        Get password change frequency statistics.

        Args:
            student_id: Student ID
            days: Number of days to look back

        Returns:
            Dictionary with frequency statistics
        """
        since_date = datetime.utcnow() - timedelta(days=days)

        pipeline = [
            {
                "$match": {
                    "student_id": student_id,
                    "created_at": {"$gte": since_date}
                }
            },
            {
                "$group": {
                    "_id": None,
                    "total_changes": {"$sum": 1},
                    "first_change": {"$min": "$created_at"},
                    "last_change": {"$max": "$created_at"},
                    "default_passwords": {
                        "$sum": {"$cond": [{"$eq": ["$is_default_password", True]}, 1, 0]}
                    }
                }
            }
        ]

        result = await self.collection.aggregate(pipeline).to_list(length=1)

        if result:
            stats = result[0]
            return {
                "total_changes": stats["total_changes"],
                "first_change": stats["first_change"],
                "last_change": stats["last_change"],
                "default_passwords": stats["default_passwords"],
                "period_days": days,
                "changes_per_day": stats["total_changes"] / days if days > 0 else 0
            }
        else:
            return {
                "total_changes": 0,
                "first_change": None,
                "last_change": None,
                "default_passwords": 0,
                "period_days": days,
                "changes_per_day": 0
            }

    async def get_student_password_stats(self, student_id: str) -> Dict[str, Any]:
        """
        Get comprehensive password statistics for a student.

        Args:
            student_id: Student ID

        Returns:
            Dictionary with password statistics
        """
        # Get all password history
        history = await self.get_password_history(student_id, include_password_hashes=True)

        if not history:
            return {
                "total_passwords": 0,
                "current_password_age_days": None,
                "average_password_lifetime_days": None,
                "password_strength_trend": [],
                "default_password_count": 0,
                "last_changed": None,
                "uses_default_password": False
            }

        # Calculate statistics
        total_passwords = len(history)
        default_password_count = sum(1 for entry in history if entry.is_default_password)

        # Current password age
        current_password = history[0]  # Most recent
        current_age = (datetime.utcnow() - current_password.created_at).days

        # Average password lifetime
        if len(history) > 1:
            lifetimes = []
            for i in range(len(history) - 1):
                lifetime = (history[i].created_at - history[i + 1].created_at).days
                lifetimes.append(lifetime)
            avg_lifetime = sum(lifetimes) / len(lifetimes) if lifetimes else 0
        else:
            avg_lifetime = None

        # Password strength trend
        strength_trend = []
        for entry in history[:10]:  # Last 10 passwords
            if entry.password_strength:
                strength_trend.append({
                    "date": entry.created_at.isoformat(),
                    "score": entry.password_strength.score,
                    "level": entry.password_strength.level.value
                })

        return {
            "total_passwords": total_passwords,
            "current_password_age_days": current_age,
            "average_password_lifetime_days": avg_lifetime,
            "password_strength_trend": strength_trend,
            "default_password_count": default_password_count,
            "last_changed": current_password.created_at,
            "uses_default_password": current_password.is_default_password
        }

    async def log_password_security_event(
        self,
        student_id: str,
        event_type: str,
        event_description: str,
        success: bool,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Log a password-related security event.

        Args:
            student_id: Student ID
            event_type: Type of security event
            event_description: Description of the event
            success: Whether the operation was successful
            ip_address: IP address of the request
            user_agent: User agent string
            details: Additional event details

        Returns:
            ID of the created security event
        """
        event = PasswordSecurityEvent(
            student_id=student_id,
            event_type=event_type,
            event_description=event_description,
            ip_address=ip_address,
            user_agent=user_agent,
            success=success,
            details=details
        )

        # Insert into security events collection
        result = await self.db.password_security_events.insert_one(event.dict())
        return str(result.inserted_id)

    async def get_security_events(
        self,
        student_id: str,
        limit: int = 50,
        event_type: Optional[str] = None
    ) -> List[PasswordSecurityEvent]:
        """
        Get security events for a student.

        Args:
            student_id: Student ID
            limit: Maximum number of events to return
            event_type: Filter by event type

        Returns:
            List of security events
        """
        query = {"student_id": student_id}
        if event_type:
            query["event_type"] = event_type

        cursor = self.db.password_security_events.find(query).sort("timestamp", -1).limit(limit)

        events = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id", None))
            events.append(PasswordSecurityEvent(**doc))

        return events

    def _hash_password(self, password: str) -> str:
        """
        Hash a password for comparison (using the same method as main authentication).

        Args:
            password: Password to hash

        Returns:
            Hashed password
        """
        # Use the same hashing method as the main authentication system
        # This should match the method used in your auth system
        salt = secrets.token_hex(32)
        pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        return f"pbkdf2_sha256${salt}${pwd_hash.hex()}"

    def _compare_password_hashes(self, hash1: str, hash2: str) -> bool:
        """
        Compare two password hashes securely.

        Args:
            hash1: First password hash
            hash2: Second password hash

        Returns:
            True if hashes match
        """
        # Use constant-time comparison
        return secrets.compare_digest(hash1, hash2)

    async def validate_password_change(
        self,
        student_id: str,
        current_password: Optional[str],
        new_password: str,
        confirm_password: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Validate and process a password change request.

        Args:
            student_id: Student ID
            current_password: Current password (for verification)
            new_password: New password
            confirm_password: Password confirmation
            ip_address: Request IP address
            user_agent: Request user agent

        Returns:
            Dictionary with validation result
        """
        result = {
            "success": False,
            "errors": [],
            "warnings": [],
            "validation_result": None
        }

        try:
            # Check if new password and confirmation match
            if new_password != confirm_password:
                result["errors"].append("New password and confirmation do not match")
                await self.log_password_security_event(
                    student_id,
                    "password_change_mismatch",
                    "Password change failed: passwords do not match",
                    False,
                    ip_address,
                    user_agent
                )
                return result

            # Validate new password strength
            validation_result = self.validator.validate_password(new_password)
            result["validation_result"] = validation_result

            if not validation_result.is_valid:
                result["errors"].extend(validation_result.errors)
                await self.log_password_security_event(
                    student_id,
                    "password_change_weak",
                    "Password change failed: password does not meet requirements",
                    False,
                    ip_address,
                    user_agent
                )
                return result

            # Check password history
            if not await self.check_password_history(student_id, new_password):
                result["errors"].append("Password has been used before. Please choose a different password.")
                await self.log_password_security_event(
                    student_id,
                    "password_change_reused",
                    "Password change failed: password reuse detected",
                    False,
                    ip_address,
                    user_agent
                )
                return result

            # Add warnings if any
            result["warnings"].extend(validation_result.warnings)

            result["success"] = True

            await self.log_password_security_event(
                student_id,
                "password_change_validated",
                "Password change validation successful",
                True,
                ip_address,
                user_agent,
                {
                    "password_score": validation_result.score,
                    "password_strength": validation_result.strength.level.value
                }
            )

        except Exception as e:
            result["errors"].append("An error occurred during password validation")
            await self.log_password_security_event(
                student_id,
                "password_change_error",
                f"Password change validation error: {str(e)}",
                False,
                ip_address,
                user_agent
            )

        return result

    async def get_password_compliance_report(self, days: int = 30) -> Dict[str, Any]:
        """
        Get a compliance report for password policies.

        Args:
            days: Number of days to include in the report

        Returns:
            Compliance report statistics
        """
        since_date = datetime.utcnow() - timedelta(days=days)

        # Aggregate password changes and security events
        pipeline = [
            {
                "$match": {
                    "created_at": {"$gte": since_date}
                }
            },
            {
                "$group": {
                    "_id": None,
                    "total_changes": {"$sum": 1},
                    "default_passwords": {
                        "$sum": {"$cond": [{"$eq": ["$is_default_password", True]}, 1, 0]}
                    },
                    "unique_students": {"$addToSet": "$student_id"}
                }
            }
        ]

        history_stats = await self.collection.aggregate(pipeline).to_list(length=1)

        # Get security events for the same period
        security_pipeline = [
            {
                "$match": {
                    "timestamp": {"$gte": since_date}
                }
            },
            {
                "$group": {
                    "_id": "$event_type",
                    "count": {"$sum": 1},
                    "success": {"$sum": {"$cond": ["$success", 1, 0]}}
                }
            }
        ]

        security_stats = await self.db.password_security_events.aggregate(security_pipeline).to_list(length=None)

        return {
            "period_days": days,
            "total_password_changes": history_stats[0]["total_changes"] if history_stats else 0,
            "default_password_changes": history_stats[0]["default_passwords"] if history_stats else 0,
            "unique_students_changed": len(history_stats[0]["unique_students"]) if history_stats else 0,
            "security_events": dict((stat["_id"], {
                "total": stat["count"],
                "successful": stat["success"],
                "failed": stat["count"] - stat["success"]
            }) for stat in security_stats)
        }