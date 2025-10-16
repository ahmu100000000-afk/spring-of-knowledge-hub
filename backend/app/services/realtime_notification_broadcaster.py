"""
Real-time Notification Broadcaster - Pushes notifications via WebSocket
"""
import asyncio
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from bson import ObjectId

from ..utils.websocket_manager import get_websocket_manager, MessageType, WebSocketMessage
from ..models.notifications import NotificationType, NotificationPriority

logger = logging.getLogger(__name__)


class RealtimeNotificationBroadcaster:
    """Broadcasts notifications to connected WebSocket clients in real-time"""

    def __init__(self, db):
        self.db = db
        self.websocket_manager = None

    def set_websocket_manager(self, ws_manager):
        """Set WebSocket manager instance"""
        self.websocket_manager = ws_manager

    async def broadcast_notification(
        self,
        notification_id: str,
        user_ids: List[str],
        notification_data: Dict[str, Any] = None
    ):
        """Broadcast notification to specific users via WebSocket"""
        try:
            if not self.websocket_manager:
                logger.warning("WebSocket manager not initialized, skipping broadcast")
                return

            # Fetch notification if data not provided
            if not notification_data:
                notification = await self.db["notifications"].find_one(
                    {"_id": ObjectId(notification_id)}
                )
                if not notification:
                    logger.error(f"Notification {notification_id} not found")
                    return
                notification_data = self._serialize_notification(notification)

            # Create WebSocket message
            message = WebSocketMessage(
                type=MessageType.NOTIFICATION,
                payload=notification_data
            )

            # Get all connection IDs for target users
            connection_ids = set()
            for user_id in user_ids:
                user_connections = self.websocket_manager.user_connections.get(user_id, set())
                connection_ids.update(user_connections)

            if not connection_ids:
                logger.debug(f"No active connections for users {user_ids}")
                return

            # Broadcast to all connections
            await self.websocket_manager._broadcast_message(connection_ids, message)

            logger.info(f"Broadcasted notification {notification_id} to {len(connection_ids)} connections")

        except Exception as e:
            logger.error(f"Error broadcasting notification: {e}")

    async def broadcast_system_notification(
        self,
        title: str,
        message: str,
        notification_type: str,
        priority: str = "medium",
        branch_id: str = None,
        action_url: str = None,
        metadata: Dict[str, Any] = None
    ):
        """Broadcast system-wide notification"""
        try:
            if not self.websocket_manager:
                logger.warning("WebSocket manager not initialized")
                return

            notification_data = {
                "id": str(ObjectId()),
                "title": title,
                "message": message,
                "type": notification_type,
                "priority": priority,
                "action_url": action_url,
                "metadata": metadata or {},
                "timestamp": datetime.utcnow().isoformat(),
                "is_system": True
            }

            message = WebSocketMessage(
                type=MessageType.SYSTEM_ALERT,
                payload=notification_data
            )

            # Broadcast to branch or all connections
            if branch_id:
                connection_ids = self.websocket_manager.branch_connections.get(branch_id, set())
            else:
                connection_ids = set(self.websocket_manager.connections.keys())

            await self.websocket_manager._broadcast_message(connection_ids, message, branch_id)

            logger.info(f"Broadcasted system notification to {len(connection_ids)} connections")

        except Exception as e:
            logger.error(f"Error broadcasting system notification: {e}")

    async def broadcast_data_update(
        self,
        collection: str,
        event_type: str,
        document_id: str,
        data: Dict[str, Any],
        branch_id: str = None,
        affected_users: List[str] = None
    ):
        """Broadcast real-time data updates"""
        try:
            if not self.websocket_manager:
                return

            message = WebSocketMessage(
                type=MessageType.DATA_UPDATE,
                payload={
                    "collection": collection,
                    "event_type": event_type,
                    "document_id": document_id,
                    "data": data,
                    "branch_id": branch_id,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Determine recipients
            if affected_users:
                connection_ids = set()
                for user_id in affected_users:
                    connection_ids.update(
                        self.websocket_manager.user_connections.get(user_id, set())
                    )
            elif branch_id:
                connection_ids = self.websocket_manager.branch_connections.get(branch_id, set())
            else:
                # Broadcast to all subscribed to this collection
                connection_ids = self.websocket_manager.subscriptions.get(collection, set())

            await self.websocket_manager._broadcast_message(connection_ids, message, branch_id)

        except Exception as e:
            logger.error(f"Error broadcasting data update: {e}")

    async def notify_grade_posted(
        self,
        student_id: str,
        student_name: str,
        subject_name: str,
        grade: str,
        teacher_name: str,
        metadata: Dict[str, Any] = None
    ):
        """Send grade posted notification to parents and student"""
        try:
            # Get parent IDs
            parent_links = await self.db["parent_student_links"].find({
                "student_id": student_id
            }).to_list(None)

            parent_ids = [link["parent_id"] for link in parent_links]

            # Add student to recipients
            user_ids = parent_ids + [student_id]

            notification_data = {
                "id": str(ObjectId()),
                "title": f"New Grade Posted - {student_name}",
                "message": f"{student_name} received grade {grade} in {subject_name}",
                "type": NotificationType.ACADEMIC.value,
                "priority": NotificationPriority.HIGH.value if grade in ['F', 'D'] else NotificationPriority.MEDIUM.value,
                "metadata": {
                    "student_id": student_id,
                    "student_name": student_name,
                    "subject_name": subject_name,
                    "grade": grade,
                    "teacher_name": teacher_name,
                    **(metadata or {})
                },
                "timestamp": datetime.utcnow().isoformat(),
                "category": "academic"
            }

            await self.broadcast_notification(None, user_ids, notification_data)

        except Exception as e:
            logger.error(f"Error notifying grade posted: {e}")

    async def notify_attendance_marked(
        self,
        student_id: str,
        student_name: str,
        status: str,
        date: str,
        class_name: str = None,
        metadata: Dict[str, Any] = None
    ):
        """Send attendance notification to parents"""
        try:
            # Get parent IDs
            parent_links = await self.db["parent_student_links"].find({
                "student_id": student_id
            }).to_list(None)

            parent_ids = [link["parent_id"] for link in parent_links]

            if status.lower() in ['absent', 'late']:
                notification_data = {
                    "id": str(ObjectId()),
                    "title": f"Attendance Alert - {student_name}",
                    "message": f"{student_name} was marked {status} on {date}" + (f" in {class_name}" if class_name else ""),
                    "type": NotificationType.ATTENDANCE_ALERT.value,
                    "priority": NotificationPriority.HIGH.value if status.lower() == 'absent' else NotificationPriority.MEDIUM.value,
                    "metadata": {
                        "student_id": student_id,
                        "student_name": student_name,
                        "status": status,
                        "date": date,
                        "class_name": class_name,
                        **(metadata or {})
                    },
                    "timestamp": datetime.utcnow().isoformat(),
                    "category": "attendance"
                }

                await self.broadcast_notification(None, parent_ids, notification_data)

        except Exception as e:
            logger.error(f"Error notifying attendance: {e}")

    async def notify_payment_received(
        self,
        student_id: str,
        student_name: str,
        amount: float,
        payment_method: str,
        receipt_number: str = None,
        metadata: Dict[str, Any] = None
    ):
        """Send payment received notification"""
        try:
            # Get parent IDs
            parent_links = await self.db["parent_student_links"].find({
                "student_id": student_id
            }).to_list(None)

            parent_ids = [link["parent_id"] for link in parent_links]
            user_ids = parent_ids + [student_id]

            notification_data = {
                "id": str(ObjectId()),
                "title": "Payment Received",
                "message": f"Payment of ${amount:.2f} received for {student_name}",
                "type": NotificationType.PAYMENT_REMINDER.value,
                "priority": NotificationPriority.MEDIUM.value,
                "metadata": {
                    "student_id": student_id,
                    "student_name": student_name,
                    "amount": amount,
                    "payment_method": payment_method,
                    "receipt_number": receipt_number,
                    **(metadata or {})
                },
                "timestamp": datetime.utcnow().isoformat(),
                "category": "finance"
            }

            await self.broadcast_notification(None, user_ids, notification_data)

        except Exception as e:
            logger.error(f"Error notifying payment: {e}")

    async def notify_exam_scheduled(
        self,
        class_ids: List[str],
        exam_name: str,
        exam_date: str,
        subject_name: str,
        metadata: Dict[str, Any] = None
    ):
        """Send exam scheduled notification to students and parents"""
        try:
            # Get all students in the classes
            enrollments = await self.db["student_enrollments"].find({
                "class_id": {"$in": class_ids},
                "status": "active"
            }).to_list(None)

            student_ids = [e["student_id"] for e in enrollments]

            # Get parent IDs for all students
            parent_links = await self.db["parent_student_links"].find({
                "student_id": {"$in": student_ids}
            }).to_list(None)

            parent_ids = [link["parent_id"] for link in parent_links]
            user_ids = list(set(student_ids + parent_ids))

            notification_data = {
                "id": str(ObjectId()),
                "title": f"Exam Scheduled - {exam_name}",
                "message": f"{subject_name} exam scheduled for {exam_date}",
                "type": NotificationType.EXAM_NOTIFICATION.value,
                "priority": NotificationPriority.HIGH.value,
                "metadata": {
                    "exam_name": exam_name,
                    "exam_date": exam_date,
                    "subject_name": subject_name,
                    **(metadata or {})
                },
                "timestamp": datetime.utcnow().isoformat(),
                "category": "academic"
            }

            await self.broadcast_notification(None, user_ids, notification_data)

        except Exception as e:
            logger.error(f"Error notifying exam scheduled: {e}")

    def _serialize_notification(self, notification: Dict[str, Any]) -> Dict[str, Any]:
        """Convert MongoDB notification to serializable dict"""
        return {
            "id": str(notification["_id"]),
            "notification_code": notification.get("notification_code"),
            "title": notification.get("title"),
            "message": notification.get("message"),
            "type": notification.get("notification_type"),
            "priority": notification.get("priority"),
            "sender_name": notification.get("sender_name"),
            "action_url": notification.get("action_url"),
            "action_text": notification.get("action_text"),
            "metadata": notification.get("metadata", {}),
            "timestamp": notification.get("created_at").isoformat() if notification.get("created_at") else None,
            "read": False  # Will be updated per recipient
        }


# Global broadcaster instance
_broadcaster_instance = None


def get_notification_broadcaster(db) -> RealtimeNotificationBroadcaster:
    """Get global notification broadcaster instance"""
    global _broadcaster_instance
    if _broadcaster_instance is None:
        _broadcaster_instance = RealtimeNotificationBroadcaster(db)
    return _broadcaster_instance
