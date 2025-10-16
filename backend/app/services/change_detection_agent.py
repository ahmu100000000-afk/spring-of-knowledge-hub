"""
Change Detection Agent - Monitors MongoDB changes and triggers notifications
"""
import asyncio
import logging
from typing import Dict, List, Any, Optional, Callable
from datetime import datetime
from bson import ObjectId

from .notification_service import NotificationService
from .realtime_notification_broadcaster import RealtimeNotificationBroadcaster
from ..models.notifications import NotificationType, NotificationPriority, RecipientType

logger = logging.getLogger(__name__)


class ChangeDetectionAgent:
    """Monitors database changes and triggers appropriate notifications"""

    def __init__(
        self,
        db,
        notification_service: NotificationService,
        broadcaster: RealtimeNotificationBroadcaster
    ):
        self.db = db
        self.notification_service = notification_service
        self.broadcaster = broadcaster
        self.change_handlers: Dict[str, List[Callable]] = {}
        self.is_running = False

    def register_handler(self, collection_name: str, handler: Callable):
        """Register change handler for a collection"""
        if collection_name not in self.change_handlers:
            self.change_handlers[collection_name] = []
        self.change_handlers[collection_name].append(handler)
        logger.info(f"Registered change handler for {collection_name}")

    async def start(self):
        """Start monitoring changes"""
        if self.is_running:
            return

        self.is_running = True
        logger.info("Starting change detection agent")

        # Register default handlers
        self._register_default_handlers()

        # Start monitoring (will be triggered by data_sync events)
        logger.info("Change detection agent started")

    async def stop(self):
        """Stop monitoring changes"""
        self.is_running = False
        logger.info("Change detection agent stopped")

    def _register_default_handlers(self):
        """Register default change handlers for key collections"""

        # Grades
        self.register_handler("grades", self._handle_grade_change)
        self.register_handler("exam_results", self._handle_exam_result_change)

        # Attendance
        self.register_handler("attendance", self._handle_attendance_change)

        # Payments
        self.register_handler("payments", self._handle_payment_change)
        self.register_handler("payment_details", self._handle_payment_detail_change)

        # Exams
        self.register_handler("exams", self._handle_exam_change)

        # Assignments
        self.register_handler("assignments", self._handle_assignment_change)

        # Students
        self.register_handler("students", self._handle_student_change)

        # Classes
        self.register_handler("classes", self._handle_class_change)

        # Announcements/Communications
        self.register_handler("announcements", self._handle_announcement_change)
        self.register_handler("messages", self._handle_message_change)

        # Discipline
        self.register_handler("incidents", self._handle_incident_change)
        self.register_handler("disciplinary_actions", self._handle_disciplinary_action_change)

    async def handle_change_event(self, sync_event):
        """Handle a sync event from the data sync system"""
        try:
            if not self.is_running:
                return

            collection_name = sync_event.collection_name
            handlers = self.change_handlers.get(collection_name, [])

            for handler in handlers:
                try:
                    await handler(sync_event)
                except Exception as e:
                    logger.error(f"Error in change handler for {collection_name}: {e}")

        except Exception as e:
            logger.error(f"Error handling change event: {e}")

    # ==================== Grade Changes ====================

    async def _handle_grade_change(self, sync_event):
        """Handle grade posting/update"""
        try:
            if sync_event.event_type.value not in ["insert", "update"]:
                return

            grade_doc = sync_event.full_document
            if not grade_doc:
                return

            student_id = grade_doc.get("student_id")
            subject_id = grade_doc.get("subject_id")
            grade_value = grade_doc.get("grade")

            # Fetch student and subject details
            student = await self.db["students"].find_one({"_id": ObjectId(student_id)})
            subject = await self.db["subjects"].find_one({"_id": ObjectId(subject_id)})

            if not student or not subject:
                return

            student_name = student.get("name", "Student")
            subject_name = subject.get("name", "Subject")
            teacher_id = grade_doc.get("teacher_id")

            teacher_name = "Teacher"
            if teacher_id:
                teacher = await self.db["teachers"].find_one({"_id": ObjectId(teacher_id)})
                if teacher:
                    teacher_name = teacher.get("name", "Teacher")

            # Create notification
            notification_id = await self.notification_service.create_notification(
                title=f"New Grade Posted - {student_name}",
                message=f"{student_name} received grade {grade_value} in {subject_name}",
                notification_type=NotificationType.ACADEMIC,
                sender_id=teacher_id or "system",
                sender_name=teacher_name,
                sender_role="teacher",
                recipient_type=RecipientType.CUSTOM,
                target_users=[],  # Will be resolved by parent lookup
                priority=NotificationPriority.HIGH if grade_value in ['F', 'D'] else NotificationPriority.MEDIUM,
                metadata={
                    "student_id": student_id,
                    "subject_id": subject_id,
                    "grade": grade_value,
                    "subject_name": subject_name
                }
            )

            # Send via WebSocket to parents and student
            await self.broadcaster.notify_grade_posted(
                student_id=student_id,
                student_name=student_name,
                subject_name=subject_name,
                grade=grade_value,
                teacher_name=teacher_name,
                metadata={"notification_id": notification_id}
            )

        except Exception as e:
            logger.error(f"Error handling grade change: {e}")

    async def _handle_exam_result_change(self, sync_event):
        """Handle exam result posting"""
        try:
            if sync_event.event_type.value not in ["insert", "update"]:
                return

            result_doc = sync_event.full_document
            if not result_doc:
                return

            student_id = result_doc.get("student_id")
            exam_id = result_doc.get("exam_id")

            # Fetch student and exam details
            student = await self.db["students"].find_one({"_id": ObjectId(student_id)})
            exam = await self.db["exams"].find_one({"_id": ObjectId(exam_id)})

            if not student or not exam:
                return

            student_name = student.get("name", "Student")
            exam_name = exam.get("exam_name", "Exam")
            marks_obtained = result_doc.get("marks_obtained", 0)
            total_marks = result_doc.get("total_marks", 100)
            percentage = (marks_obtained / total_marks * 100) if total_marks > 0 else 0

            # Create notification
            notification_id = await self.notification_service.create_notification(
                title=f"Exam Result Posted - {exam_name}",
                message=f"{student_name} scored {marks_obtained}/{total_marks} ({percentage:.1f}%) in {exam_name}",
                notification_type=NotificationType.EXAM_NOTIFICATION,
                sender_id="system",
                sender_name="Exam System",
                sender_role="system",
                recipient_type=RecipientType.CUSTOM,
                priority=NotificationPriority.HIGH if percentage < 50 else NotificationPriority.MEDIUM,
                metadata={
                    "student_id": student_id,
                    "exam_id": exam_id,
                    "marks_obtained": marks_obtained,
                    "total_marks": total_marks,
                    "percentage": percentage
                }
            )

            # Broadcast to parents and student
            parent_links = await self.db["parent_student_links"].find({
                "student_id": student_id
            }).to_list(None)
            parent_ids = [link["parent_id"] for link in parent_links]
            user_ids = parent_ids + [student_id]

            notification_data = {
                "id": notification_id,
                "title": f"Exam Result Posted - {exam_name}",
                "message": f"{student_name} scored {marks_obtained}/{total_marks}",
                "type": NotificationType.EXAM_NOTIFICATION.value,
                "priority": NotificationPriority.HIGH.value if percentage < 50 else NotificationPriority.MEDIUM.value,
                "metadata": {
                    "exam_name": exam_name,
                    "marks_obtained": marks_obtained,
                    "total_marks": total_marks,
                    "percentage": percentage
                },
                "timestamp": datetime.utcnow().isoformat()
            }

            await self.broadcaster.broadcast_notification(notification_id, user_ids, notification_data)

        except Exception as e:
            logger.error(f"Error handling exam result change: {e}")

    # ==================== Attendance Changes ====================

    async def _handle_attendance_change(self, sync_event):
        """Handle attendance marking"""
        try:
            if sync_event.event_type.value not in ["insert", "update"]:
                return

            attendance_doc = sync_event.full_document
            if not attendance_doc:
                return

            student_id = attendance_doc.get("student_id")
            status = attendance_doc.get("status", "present")
            date = attendance_doc.get("date")

            # Only notify for absent/late
            if status.lower() not in ['absent', 'late']:
                return

            student = await self.db["students"].find_one({"_id": ObjectId(student_id)})
            if not student:
                return

            student_name = student.get("name", "Student")
            class_name = attendance_doc.get("class_name")

            # Send notification
            await self.broadcaster.notify_attendance_marked(
                student_id=student_id,
                student_name=student_name,
                status=status,
                date=date if isinstance(date, str) else date.isoformat() if date else datetime.utcnow().isoformat(),
                class_name=class_name
            )

        except Exception as e:
            logger.error(f"Error handling attendance change: {e}")

    # ==================== Payment Changes ====================

    async def _handle_payment_change(self, sync_event):
        """Handle payment received"""
        try:
            if sync_event.event_type.value != "insert":
                return

            payment_doc = sync_event.full_document
            if not payment_doc:
                return

            student_id = payment_doc.get("student_id")
            amount = payment_doc.get("amount", 0)
            payment_method = payment_doc.get("payment_method", "cash")
            status = payment_doc.get("status", "pending")

            if status != "completed":
                return

            student = await self.db["students"].find_one({"_id": ObjectId(student_id)})
            if not student:
                return

            student_name = student.get("name", "Student")

            # Send payment notification
            await self.broadcaster.notify_payment_received(
                student_id=student_id,
                student_name=student_name,
                amount=float(amount),
                payment_method=payment_method,
                receipt_number=payment_doc.get("receipt_number"),
                metadata={"payment_id": str(sync_event.document_id)}
            )

        except Exception as e:
            logger.error(f"Error handling payment change: {e}")

    async def _handle_payment_detail_change(self, sync_event):
        """Handle payment detail updates"""
        # Similar to payment change, handles detailed payment records
        await self._handle_payment_change(sync_event)

    # ==================== Exam Changes ====================

    async def _handle_exam_change(self, sync_event):
        """Handle exam scheduled/updated"""
        try:
            if sync_event.event_type.value != "insert":
                return

            exam_doc = sync_event.full_document
            if not exam_doc:
                return

            exam_name = exam_doc.get("exam_name", "Exam")
            exam_date = exam_doc.get("exam_date")
            subject_id = exam_doc.get("subject_id")
            class_ids = exam_doc.get("class_ids", [])

            if not class_ids:
                return

            subject = await self.db["subjects"].find_one({"_id": ObjectId(subject_id)})
            subject_name = subject.get("name", "Subject") if subject else "Subject"

            # Notify students and parents
            await self.broadcaster.notify_exam_scheduled(
                class_ids=class_ids,
                exam_name=exam_name,
                exam_date=exam_date if isinstance(exam_date, str) else exam_date.isoformat() if exam_date else "TBD",
                subject_name=subject_name,
                metadata={"exam_id": str(sync_event.document_id)}
            )

        except Exception as e:
            logger.error(f"Error handling exam change: {e}")

    # ==================== Assignment Changes ====================

    async def _handle_assignment_change(self, sync_event):
        """Handle assignment created/updated"""
        try:
            if sync_event.event_type.value != "insert":
                return

            assignment_doc = sync_event.full_document
            if not assignment_doc:
                return

            title = assignment_doc.get("title", "Assignment")
            due_date = assignment_doc.get("due_date")
            class_ids = assignment_doc.get("class_ids", [])

            if not class_ids:
                return

            # Get all students in classes
            enrollments = await self.db["student_enrollments"].find({
                "class_id": {"$in": class_ids},
                "status": "active"
            }).to_list(None)

            student_ids = [e["student_id"] for e in enrollments]
            if not student_ids:
                return

            # Get parent IDs
            parent_links = await self.db["parent_student_links"].find({
                "student_id": {"$in": student_ids}
            }).to_list(None)

            parent_ids = [link["parent_id"] for link in parent_links]
            user_ids = list(set(student_ids + parent_ids))

            # Create notification
            notification_id = await self.notification_service.create_notification(
                title=f"New Assignment: {title}",
                message=f"New assignment due on {due_date}",
                notification_type=NotificationType.ASSIGNMENT_DUE,
                sender_id="system",
                sender_name="Assignment System",
                sender_role="system",
                recipient_type=RecipientType.CUSTOM,
                target_users=user_ids,
                priority=NotificationPriority.MEDIUM,
                metadata={"assignment_id": str(sync_event.document_id)}
            )

            # Broadcast
            await self.broadcaster.broadcast_notification(notification_id, user_ids)

        except Exception as e:
            logger.error(f"Error handling assignment change: {e}")

    # ==================== Student Changes ====================

    async def _handle_student_change(self, sync_event):
        """Handle student status/info changes"""
        try:
            if sync_event.event_type.value != "update":
                return

            student_doc = sync_event.full_document
            updated_fields = sync_event.updated_fields or {}

            # Check for status changes
            if "status" in updated_fields:
                student_id = str(sync_event.document_id)
                new_status = updated_fields["status"]
                student_name = student_doc.get("name", "Student")

                # Notify parents of status change
                parent_links = await self.db["parent_student_links"].find({
                    "student_id": student_id
                }).to_list(None)

                if parent_links:
                    parent_ids = [link["parent_id"] for link in parent_links]

                    notification_id = await self.notification_service.create_notification(
                        title=f"Student Status Update - {student_name}",
                        message=f"{student_name}'s status changed to {new_status}",
                        notification_type=NotificationType.SYSTEM,
                        sender_id="system",
                        sender_name="System",
                        sender_role="system",
                        recipient_type=RecipientType.CUSTOM,
                        target_users=parent_ids,
                        priority=NotificationPriority.HIGH,
                        metadata={
                            "student_id": student_id,
                            "new_status": new_status
                        }
                    )

                    await self.broadcaster.broadcast_notification(notification_id, parent_ids)

        except Exception as e:
            logger.error(f"Error handling student change: {e}")

    # ==================== Class Changes ====================

    async def _handle_class_change(self, sync_event):
        """Handle class schedule/teacher changes"""
        try:
            if sync_event.event_type.value != "update":
                return

            updated_fields = sync_event.updated_fields or {}

            # Check for teacher reassignment
            if "teacher_id" in updated_fields:
                class_doc = sync_event.full_document
                class_name = class_doc.get("class_name", "Class")

                # Get all students in class
                enrollments = await self.db["student_enrollments"].find({
                    "class_id": str(sync_event.document_id),
                    "status": "active"
                }).to_list(None)

                if enrollments:
                    student_ids = [e["student_id"] for e in enrollments]

                    # Get parents
                    parent_links = await self.db["parent_student_links"].find({
                        "student_id": {"$in": student_ids}
                    }).to_list(None)

                    if parent_links:
                        parent_ids = [link["parent_id"] for link in parent_links]
                        user_ids = list(set(student_ids + parent_ids))

                        notification_id = await self.notification_service.create_notification(
                            title=f"Class Update - {class_name}",
                            message=f"Teacher assignment updated for {class_name}",
                            notification_type=NotificationType.SYSTEM,
                            sender_id="system",
                            sender_name="System",
                            sender_role="system",
                            recipient_type=RecipientType.CUSTOM,
                            target_users=user_ids,
                            priority=NotificationPriority.MEDIUM
                        )

                        await self.broadcaster.broadcast_notification(notification_id, user_ids)

        except Exception as e:
            logger.error(f"Error handling class change: {e}")

    # ==================== Communication Changes ====================

    async def _handle_announcement_change(self, sync_event):
        """Handle new announcements"""
        try:
            if sync_event.event_type.value != "insert":
                return

            announcement_doc = sync_event.full_document
            if not announcement_doc:
                return

            title = announcement_doc.get("title", "Announcement")
            content = announcement_doc.get("content", "")
            target_audience = announcement_doc.get("target_audience", "all")

            # Create notification based on target audience
            notification_id = await self.notification_service.create_notification(
                title=title,
                message=content[:200],  # Truncate for notification
                notification_type=NotificationType.ANNOUNCEMENT,
                sender_id=announcement_doc.get("created_by", "system"),
                sender_name=announcement_doc.get("author_name", "Administration"),
                sender_role="admin",
                recipient_type=RecipientType(target_audience) if target_audience in RecipientType.__members__.values() else RecipientType.ALL_USERS,
                priority=NotificationPriority.MEDIUM,
                action_url=f"/announcements/{sync_event.document_id}"
            )

            # Send notification based on audience
            await self.notification_service.send_notification(notification_id)

        except Exception as e:
            logger.error(f"Error handling announcement change: {e}")

    async def _handle_message_change(self, sync_event):
        """Handle new direct messages"""
        try:
            if sync_event.event_type.value != "insert":
                return

            message_doc = sync_event.full_document
            if not message_doc:
                return

            recipient_ids = message_doc.get("recipient_ids", [])
            if not recipient_ids:
                return

            sender_id = message_doc.get("sender_id")
            sender = await self.db["users"].find_one({"_id": ObjectId(sender_id)})
            sender_name = sender.get("full_name", "User") if sender else "User"

            # Create notification for each recipient
            for recipient_id in recipient_ids:
                notification_id = await self.notification_service.create_notification(
                    title=f"New Message from {sender_name}",
                    message=message_doc.get("content", "")[:100],
                    notification_type=NotificationType.SYSTEM,
                    sender_id=sender_id,
                    sender_name=sender_name,
                    sender_role=sender.get("role", "user") if sender else "user",
                    recipient_type=RecipientType.CUSTOM,
                    target_users=[recipient_id],
                    priority=NotificationPriority.MEDIUM,
                    action_url=f"/messages/{sync_event.document_id}"
                )

                await self.broadcaster.broadcast_notification(notification_id, [recipient_id])

        except Exception as e:
            logger.error(f"Error handling message change: {e}")

    # ==================== Discipline Changes ====================

    async def _handle_incident_change(self, sync_event):
        """Handle disciplinary incidents"""
        try:
            if sync_event.event_type.value != "insert":
                return

            incident_doc = sync_event.full_document
            if not incident_doc:
                return

            student_id = incident_doc.get("student_id")
            incident_type = incident_doc.get("incident_type", "Incident")

            student = await self.db["students"].find_one({"_id": ObjectId(student_id)})
            if not student:
                return

            student_name = student.get("name", "Student")

            # Notify parents
            parent_links = await self.db["parent_student_links"].find({
                "student_id": student_id
            }).to_list(None)

            if parent_links:
                parent_ids = [link["parent_id"] for link in parent_links]

                notification_id = await self.notification_service.create_notification(
                    title=f"Disciplinary Incident - {student_name}",
                    message=f"A {incident_type} incident was reported for {student_name}",
                    notification_type=NotificationType.DISCIPLINARY,
                    sender_id="system",
                    sender_name="Discipline System",
                    sender_role="system",
                    recipient_type=RecipientType.CUSTOM,
                    target_users=parent_ids,
                    priority=NotificationPriority.HIGH,
                    metadata={"incident_id": str(sync_event.document_id)}
                )

                await self.broadcaster.broadcast_notification(notification_id, parent_ids)

        except Exception as e:
            logger.error(f"Error handling incident change: {e}")

    async def _handle_disciplinary_action_change(self, sync_event):
        """Handle disciplinary actions"""
        try:
            if sync_event.event_type.value != "insert":
                return

            action_doc = sync_event.full_document
            if not action_doc:
                return

            student_id = action_doc.get("student_id")
            action_type = action_doc.get("action_type", "Action")

            student = await self.db["students"].find_one({"_id": ObjectId(student_id)})
            if not student:
                return

            student_name = student.get("name", "Student")

            # Notify parents
            parent_links = await self.db["parent_student_links"].find({
                "student_id": student_id
            }).to_list(None)

            if parent_links:
                parent_ids = [link["parent_id"] for link in parent_links]

                notification_id = await self.notification_service.create_notification(
                    title=f"Disciplinary Action - {student_name}",
                    message=f"A {action_type} action was taken for {student_name}",
                    notification_type=NotificationType.DISCIPLINARY,
                    sender_id="system",
                    sender_name="Discipline System",
                    sender_role="system",
                    recipient_type=RecipientType.CUSTOM,
                    target_users=parent_ids,
                    priority=NotificationPriority.HIGH,
                    metadata={"action_id": str(sync_event.document_id)}
                )

                await self.broadcaster.broadcast_notification(notification_id, parent_ids)

        except Exception as e:
            logger.error(f"Error handling disciplinary action change: {e}")


# Global agent instance
_change_agent_instance = None


def get_change_detection_agent(
    db,
    notification_service: NotificationService = None,
    broadcaster: RealtimeNotificationBroadcaster = None
) -> ChangeDetectionAgent:
    """Get global change detection agent instance"""
    global _change_agent_instance
    if _change_agent_instance is None:
        if not notification_service:
            notification_service = NotificationService(db)
        if not broadcaster:
            from .realtime_notification_broadcaster import get_notification_broadcaster
            broadcaster = get_notification_broadcaster(db)
        _change_agent_instance = ChangeDetectionAgent(db, notification_service, broadcaster)
    return _change_agent_instance
