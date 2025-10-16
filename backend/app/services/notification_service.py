"""
Notification Service - Core notification creation, persistence, and delivery
"""
import asyncio
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..models.notifications import (
    Notification, NotificationRecipient, NotificationPriority,
    NotificationStatus, NotificationType, NotificationChannel, RecipientType
)

logger = logging.getLogger(__name__)


class NotificationService:
    """Handles notification creation, storage, and state management"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.notifications_collection = db["notifications"]
        self.recipients_collection = db["notification_recipients"]
        self.preferences_collection = db["notification_preferences"]

    async def create_notification(
        self,
        title: str,
        message: str,
        notification_type: NotificationType,
        sender_id: str,
        sender_name: str,
        sender_role: str,
        recipient_type: RecipientType,
        target_users: List[str] = None,
        target_roles: List[str] = None,
        target_branches: List[str] = None,
        target_classes: List[str] = None,
        priority: NotificationPriority = NotificationPriority.MEDIUM,
        channels: List[NotificationChannel] = None,
        action_url: str = None,
        action_text: str = None,
        branch_id: str = None,
        metadata: Dict[str, Any] = None
    ) -> str:
        """Create and persist a new notification"""
        try:
            notification_code = f"NOT-{datetime.utcnow().strftime('%Y%m%d')}-{str(ObjectId())[:8].upper()}"

            notification_data = {
                "notification_code": notification_code,
                "title": title,
                "message": message,
                "notification_type": notification_type.value,
                "priority": priority.value,
                "sender_id": sender_id,
                "sender_name": sender_name,
                "sender_role": sender_role,
                "branch_id": branch_id,
                "recipient_type": recipient_type.value,
                "target_users": target_users or [],
                "target_roles": target_roles or [],
                "target_branches": target_branches or [],
                "target_classes": target_classes or [],
                "channels": [ch.value for ch in (channels or [NotificationChannel.IN_APP])],
                "action_url": action_url,
                "action_text": action_text,
                "status": NotificationStatus.DRAFT.value,
                "metadata": metadata or {},
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }

            result = await self.notifications_collection.insert_one(notification_data)
            notification_id = str(result.inserted_id)

            logger.info(f"Created notification {notification_code} with ID {notification_id}")
            return notification_id

        except Exception as e:
            logger.error(f"Error creating notification: {e}")
            raise

    async def send_notification(self, notification_id: str) -> Dict[str, Any]:
        """Send notification to all targeted recipients"""
        try:
            notification = await self.notifications_collection.find_one({"_id": ObjectId(notification_id)})
            if not notification:
                raise ValueError(f"Notification {notification_id} not found")

            # Get recipient list
            recipients = await self._resolve_recipients(notification)

            # Create recipient records
            recipient_ids = []
            for user in recipients:
                recipient_id = await self._create_recipient_record(notification, user)
                recipient_ids.append(recipient_id)

            # Update notification status
            await self.notifications_collection.update_one(
                {"_id": ObjectId(notification_id)},
                {
                    "$set": {
                        "status": NotificationStatus.SENT.value,
                        "sent_at": datetime.utcnow(),
                        "total_recipients": len(recipient_ids),
                        "delivered_count": 0,
                        "read_count": 0
                    }
                }
            )

            logger.info(f"Sent notification {notification_id} to {len(recipient_ids)} recipients")

            return {
                "notification_id": notification_id,
                "recipients_count": len(recipient_ids),
                "recipient_ids": recipient_ids
            }

        except Exception as e:
            logger.error(f"Error sending notification {notification_id}: {e}")
            raise

    async def _resolve_recipients(self, notification: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Resolve notification recipients based on targeting criteria"""
        try:
            users_collection = self.db["users"]
            query = {}

            recipient_type = notification.get("recipient_type")

            # Specific user targeting
            if notification.get("target_users"):
                user_ids = [ObjectId(uid) for uid in notification["target_users"] if ObjectId.is_valid(uid)]
                query["_id"] = {"$in": user_ids}

            # Role-based targeting
            elif notification.get("target_roles"):
                query["role"] = {"$in": notification["target_roles"]}

            # Branch-based targeting
            elif notification.get("target_branches"):
                query["branch_id"] = {"$in": notification["target_branches"]}

            # Recipient type targeting
            elif recipient_type == "students":
                query["role"] = "student"
            elif recipient_type == "parents":
                query["role"] = "parent"
            elif recipient_type == "teachers":
                query["role"] = "teacher"
            elif recipient_type == "admins":
                query["role"] = {"$in": ["admin", "superadmin", "hq_admin"]}
            elif recipient_type == "all_users":
                query = {}

            # Class-based targeting (for students/teachers)
            if notification.get("target_classes"):
                if query.get("role") == "student":
                    enrollments = await self.db["student_enrollments"].find({
                        "class_id": {"$in": notification["target_classes"]},
                        "status": "active"
                    }).to_list(None)
                    student_ids = [e["student_id"] for e in enrollments]
                    query["_id"] = {"$in": [ObjectId(sid) for sid in student_ids if ObjectId.is_valid(sid)]}

            # Fetch users
            users = await users_collection.find(query).to_list(None)

            return users

        except Exception as e:
            logger.error(f"Error resolving recipients: {e}")
            return []

    async def _create_recipient_record(self, notification: Dict[str, Any], user: Dict[str, Any]) -> str:
        """Create a recipient record for tracking delivery status"""
        try:
            recipient_data = {
                "notification_id": str(notification["_id"]),
                "user_id": str(user["_id"]),
                "user_name": user.get("full_name", "Unknown"),
                "user_role": user.get("role", "unknown"),
                "user_email": user.get("email"),
                "user_phone": user.get("phone"),
                "in_app_status": NotificationStatus.SENT.value,
                "sent_at": datetime.utcnow(),
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }

            # Check user preferences and set channel statuses
            preferences = await self._get_user_preferences(str(user["_id"]))
            channels = notification.get("channels", [])

            if NotificationChannel.EMAIL.value in channels and preferences.get("email_enabled", True):
                recipient_data["email_status"] = NotificationStatus.SENT.value

            if NotificationChannel.SMS.value in channels and preferences.get("sms_enabled", True):
                recipient_data["sms_status"] = NotificationStatus.SENT.value

            if NotificationChannel.PUSH.value in channels and preferences.get("push_enabled", True):
                recipient_data["push_status"] = NotificationStatus.SENT.value

            result = await self.recipients_collection.insert_one(recipient_data)
            return str(result.inserted_id)

        except Exception as e:
            logger.error(f"Error creating recipient record: {e}")
            raise

    async def _get_user_preferences(self, user_id: str) -> Dict[str, Any]:
        """Get user notification preferences"""
        try:
            preferences = await self.preferences_collection.find_one({"user_id": user_id})
            return preferences or {}
        except Exception as e:
            logger.error(f"Error fetching preferences for user {user_id}: {e}")
            return {}

    async def mark_as_read(self, notification_id: str, user_id: str) -> bool:
        """Mark notification as read for a specific user"""
        try:
            result = await self.recipients_collection.update_one(
                {
                    "notification_id": notification_id,
                    "user_id": user_id
                },
                {
                    "$set": {
                        "in_app_status": NotificationStatus.READ.value,
                        "read_at": datetime.utcnow(),
                        "updated_at": datetime.utcnow()
                    }
                }
            )

            if result.modified_count > 0:
                # Update notification read count
                await self.notifications_collection.update_one(
                    {"_id": ObjectId(notification_id)},
                    {"$inc": {"read_count": 1}}
                )
                return True

            return False

        except Exception as e:
            logger.error(f"Error marking notification as read: {e}")
            return False

    async def mark_as_delivered(self, notification_id: str, user_id: str, channel: str) -> bool:
        """Mark notification as delivered via specific channel"""
        try:
            update_field = f"{channel}_status"
            result = await self.recipients_collection.update_one(
                {
                    "notification_id": notification_id,
                    "user_id": user_id
                },
                {
                    "$set": {
                        update_field: NotificationStatus.DELIVERED.value,
                        "delivered_at": datetime.utcnow(),
                        "updated_at": datetime.utcnow()
                    }
                }
            )

            if result.modified_count > 0:
                # Update notification delivered count
                await self.notifications_collection.update_one(
                    {"_id": ObjectId(notification_id)},
                    {"$inc": {"delivered_count": 1}}
                )
                return True

            return False

        except Exception as e:
            logger.error(f"Error marking notification as delivered: {e}")
            return False

    async def get_user_notifications(
        self,
        user_id: str,
        unread_only: bool = False,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get notifications for a specific user"""
        try:
            query = {"user_id": user_id}

            if unread_only:
                query["in_app_status"] = {"$ne": NotificationStatus.READ.value}

            recipients = await self.recipients_collection.find(query).sort(
                "sent_at", -1
            ).limit(limit).to_list(limit)

            # Fetch full notification details
            notifications = []
            for recipient in recipients:
                notification = await self.notifications_collection.find_one(
                    {"_id": ObjectId(recipient["notification_id"])}
                )
                if notification:
                    notification["_id"] = str(notification["_id"])
                    notification["recipient_status"] = recipient.get("in_app_status")
                    notification["read_at"] = recipient.get("read_at")
                    notifications.append(notification)

            return notifications

        except Exception as e:
            logger.error(f"Error fetching user notifications: {e}")
            return []

    async def get_unread_count(self, user_id: str) -> int:
        """Get count of unread notifications for a user"""
        try:
            count = await self.recipients_collection.count_documents({
                "user_id": user_id,
                "in_app_status": {"$ne": NotificationStatus.READ.value}
            })
            return count
        except Exception as e:
            logger.error(f"Error counting unread notifications: {e}")
            return 0

    async def delete_notification(self, notification_id: str, user_id: str) -> bool:
        """Soft delete notification for a user"""
        try:
            result = await self.recipients_collection.update_one(
                {
                    "notification_id": notification_id,
                    "user_id": user_id
                },
                {
                    "$set": {
                        "in_app_status": NotificationStatus.CANCELLED.value,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Error deleting notification: {e}")
            return False
