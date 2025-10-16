"""
Notification Scheduler Service

Handles scheduled notifications by:
- Periodically checking for due notifications
- Processing notifications at their scheduled time
- Singleton pattern for global access
"""

import asyncio
import logging
from datetime import datetime
from typing import Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)


class NotificationScheduler:
    """Singleton scheduler for processing scheduled notifications"""

    _instance: Optional['NotificationScheduler'] = None

    def __init__(self, db: AsyncIOMotorDatabase):
        """Initialize the notification scheduler"""
        self.db = db
        self.scheduler = AsyncIOScheduler()
        self._is_running = False
        self.notifications_collection = db.get_collection("notifications")

    @classmethod
    def get_instance(cls, db: Optional[AsyncIOMotorDatabase] = None) -> 'NotificationScheduler':
        """Get or create scheduler instance (singleton pattern)"""
        if cls._instance is None:
            if db is None:
                raise ValueError("Database connection required for first initialization")
            cls._instance = cls(db)
        return cls._instance

    async def process_due_notifications(self):
        """Check for and process notifications that are due"""
        try:
            now = datetime.utcnow()

            # Find all scheduled notifications that are due
            due_notifications = await self.notifications_collection.find({
                "status": "scheduled",
                "scheduled_for": {"$lte": now}
            }).to_list(length=None)

            if due_notifications:
                logger.info(f"Found {len(due_notifications)} due notifications to process")

            for notification in due_notifications:
                try:
                    notification_id = str(notification["_id"])
                    logger.info(f"Processing scheduled notification {notification_id}")

                    # Update status to pending
                    await self.notifications_collection.update_one(
                        {"_id": notification["_id"]},
                        {
                            "$set": {
                                "status": "pending",
                                "updated_at": now
                            }
                        }
                    )

                    # Process the notification
                    # Import here to avoid circular dependency
                    from ..routers.notifications import process_notification
                    await process_notification(notification_id)

                    logger.info(f"Successfully processed scheduled notification {notification_id}")
                except Exception as e:
                    logger.error(f"Error processing notification {notification.get('_id')}: {e}")
                    # Mark notification as failed
                    await self.notifications_collection.update_one(
                        {"_id": notification["_id"]},
                        {
                            "$set": {
                                "status": "failed",
                                "error": str(e),
                                "updated_at": now
                            }
                        }
                    )

        except Exception as e:
            logger.error(f"Error in process_due_notifications: {e}")

    async def start(self):
        """Start the notification scheduler"""
        if self._is_running:
            logger.warning("Notification scheduler is already running")
            return

        try:
            # Schedule the notification check to run every minute
            self.scheduler.add_job(
                self.process_due_notifications,
                trigger=IntervalTrigger(minutes=1),
                id="process_due_notifications",
                name="Process Due Notifications",
                replace_existing=True
            )

            self.scheduler.start()
            self._is_running = True

            logger.info("✅ Notification scheduler started - checking every minute")
            logger.info("   Scheduled notifications will be processed when due")

        except Exception as e:
            logger.error(f"Failed to start notification scheduler: {e}")
            raise

    async def stop(self):
        """Stop the notification scheduler"""
        if not self._is_running:
            return

        try:
            self.scheduler.shutdown(wait=False)
            self._is_running = False
            logger.info("Notification scheduler stopped")
        except Exception as e:
            logger.error(f"Error stopping notification scheduler: {e}")

    def is_running(self) -> bool:
        """Check if scheduler is running"""
        return self._is_running


# Singleton getter function
_scheduler_instance: Optional[NotificationScheduler] = None


def get_notification_scheduler(db: Optional[AsyncIOMotorDatabase] = None) -> NotificationScheduler:
    """Get the notification scheduler instance"""
    global _scheduler_instance
    if _scheduler_instance is None:
        if db is None:
            raise ValueError("Database connection required for first initialization")
        _scheduler_instance = NotificationScheduler.get_instance(db)
    return _scheduler_instance
