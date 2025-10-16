"""
Advanced Backup Scheduler Service

Provides automatic backup scheduling with:
- Configurable backup intervals (daily, weekly, etc.)
- Integration with Advanced Backup Service
- Automatic retention policy application
- Singleton pattern for global access
"""

import asyncio
import os
from datetime import datetime, time
from typing import Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from ..services.advanced_backup_service import AdvancedBackupService


class AdvancedBackupScheduler:
    """Singleton scheduler for automatic database backups"""

    _instance: Optional['AdvancedBackupScheduler'] = None

    def __init__(self, db, backup_dir: str = "./backups"):
        """Initialize the backup scheduler"""
        self.db = db
        self.backup_dir = backup_dir
        self.scheduler = AsyncIOScheduler()
        self.backup_service = AdvancedBackupService(db, backup_dir)
        self._is_running = False

        # Configuration from environment variables
        self.backup_interval = os.getenv("BACKUP_INTERVAL", "daily")  # daily, weekly, hourly
        self.backup_time = os.getenv("BACKUP_TIME", "02:00")  # HH:MM format for daily/weekly
        self.backup_day = os.getenv("BACKUP_DAY", "sunday")  # Day of week for weekly backups
        self.auto_compress = os.getenv("BACKUP_AUTO_COMPRESS", "true").lower() == "true"
        self.auto_encrypt = os.getenv("BACKUP_AUTO_ENCRYPT", "false").lower() == "true"
        self.retention_days = int(os.getenv("BACKUP_RETENTION_DAYS", "30"))
        self.retention_keep_count = int(os.getenv("BACKUP_RETENTION_KEEP_COUNT", "10"))
        self.auto_retention = os.getenv("BACKUP_AUTO_RETENTION", "true").lower() == "true"

    @classmethod
    def get_instance(cls, db=None, backup_dir: str = "./backups") -> 'AdvancedBackupScheduler':
        """Get or create scheduler instance (singleton pattern)"""
        if cls._instance is None:
            if db is None:
                raise ValueError("Database connection required for first initialization")
            cls._instance = cls(db, backup_dir)
        return cls._instance

    async def _perform_automatic_backup(self):
        """Execute automatic backup"""
        try:
            print(f"🔄 Starting automatic backup at {datetime.now()}")

            result = await self.backup_service.create_full_backup(
                user_id="system",
                user_email="system@automatic",
                user_role="system",
                compress=self.auto_compress,
                encrypt=self.auto_encrypt,
                notes=f"Automatic backup - {self.backup_interval}",
                backup_type="automatic"
            )

            print(f"✅ Automatic backup completed: {result.get('backup_id')}")

            # Apply retention policy if enabled
            if self.auto_retention:
                await self._apply_retention_policy()

        except Exception as e:
            print(f"❌ Automatic backup failed: {str(e)}")

    async def _apply_retention_policy(self):
        """Apply retention policy to clean up old backups"""
        try:
            print("🧹 Applying retention policy...")

            result = await self.backup_service.apply_retention_policy(
                retention_days=self.retention_days,
                keep_count=self.retention_keep_count
            )

            print(f"✅ Retention policy applied: deleted {result['deleted_count']} backups, "
                  f"freed {result['deleted_size']} bytes")

        except Exception as e:
            print(f"⚠️  Retention policy failed: {str(e)}")

    async def start(self):
        """Start the backup scheduler"""
        if self._is_running:
            print("⚠️  Backup scheduler already running")
            return

        try:
            # Check if another worker already has the scheduler running
            # Use MongoDB as a distributed lock
            lock_collection = self.db.scheduler_locks

            # Try to acquire lock
            lock_result = await lock_collection.find_one_and_update(
                {"lock_name": "backup_scheduler"},
                {
                    "$setOnInsert": {
                        "lock_name": "backup_scheduler",
                        "acquired_at": datetime.utcnow(),
                        "pid": os.getpid(),
                        "hostname": os.uname().nodename
                    }
                },
                upsert=True
            )

            # If lock already exists and is held by another process, don't start
            if lock_result and lock_result.get("pid") != os.getpid():
                print(f"⚠️  Backup scheduler already running in PID {lock_result.get('pid')}")
                print(f"   This worker (PID {os.getpid()}) will skip scheduler initialization")
                return

            print(f"🔒 Backup scheduler lock acquired by PID {os.getpid()}")

        except Exception as e:
            print(f"⚠️  Could not acquire scheduler lock: {e}")
            return

        try:
            # Configure backup job based on interval
            if self.backup_interval == "hourly":
                # Hourly backups
                trigger = IntervalTrigger(hours=1)
                job_id = "automatic_hourly_backup"
                description = "Hourly"

            elif self.backup_interval == "daily":
                # Daily backups at specified time
                hour, minute = self.backup_time.split(":")
                trigger = CronTrigger(hour=int(hour), minute=int(minute))
                job_id = "automatic_daily_backup"
                description = f"Daily at {self.backup_time}"

            elif self.backup_interval == "weekly":
                # Weekly backups on specified day at specified time
                hour, minute = self.backup_time.split(":")
                day_map = {
                    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
                    "friday": 4, "saturday": 5, "sunday": 6
                }
                day_of_week = day_map.get(self.backup_day.lower(), 6)
                trigger = CronTrigger(day_of_week=day_of_week, hour=int(hour), minute=int(minute))
                job_id = "automatic_weekly_backup"
                description = f"Weekly on {self.backup_day.title()} at {self.backup_time}"

            else:
                print(f"⚠️  Invalid backup interval: {self.backup_interval}. Using daily.")
                hour, minute = self.backup_time.split(":")
                trigger = CronTrigger(hour=int(hour), minute=int(minute))
                job_id = "automatic_daily_backup"
                description = f"Daily at {self.backup_time}"

            # Add job to scheduler
            self.scheduler.add_job(
                self._perform_automatic_backup,
                trigger=trigger,
                id=job_id,
                name=f"Automatic Database Backup ({description})",
                replace_existing=True
            )

            # Start scheduler
            self.scheduler.start()
            self._is_running = True

            print(f"✅ Automatic backup scheduler started")
            print(f"   Schedule: {description}")
            print(f"   Compression: {'Enabled' if self.auto_compress else 'Disabled'}")
            print(f"   Encryption: {'Enabled' if self.auto_encrypt else 'Disabled'}")
            print(f"   Auto-retention: {'Enabled' if self.auto_retention else 'Disabled'}")
            if self.auto_retention:
                print(f"   Retention: {self.retention_days} days, keep {self.retention_keep_count} backups")

        except Exception as e:
            print(f"❌ Failed to start backup scheduler: {str(e)}")
            raise

    async def stop(self):
        """Stop the backup scheduler"""
        if not self._is_running:
            print("⚠️  Backup scheduler not running")
            return

        try:
            self.scheduler.shutdown(wait=True)
            self._is_running = False

            # Release the distributed lock
            try:
                lock_collection = self.db.scheduler_locks
                await lock_collection.delete_one({
                    "lock_name": "backup_scheduler",
                    "pid": os.getpid()
                })
                print(f"🔓 Backup scheduler lock released by PID {os.getpid()}")
            except Exception as e:
                print(f"⚠️  Could not release scheduler lock: {e}")

            print("✅ Automatic backup scheduler stopped")
        except Exception as e:
            print(f"❌ Failed to stop backup scheduler: {str(e)}")
            raise

    def is_running(self) -> bool:
        """Check if scheduler is running"""
        return self._is_running

    def get_status(self) -> dict:
        """Get scheduler status and configuration"""
        next_run = None
        jobs = []

        if self._is_running and self.scheduler:
            for job in self.scheduler.get_jobs():
                jobs.append({
                    "id": job.id,
                    "name": job.name,
                    "next_run": job.next_run_time.isoformat() if job.next_run_time else None
                })
                if job.next_run_time and (next_run is None or job.next_run_time < next_run):
                    next_run = job.next_run_time

        return {
            "is_running": self._is_running,
            "interval": self.backup_interval,
            "backup_time": self.backup_time,
            "backup_day": self.backup_day if self.backup_interval == "weekly" else None,
            "auto_compress": self.auto_compress,
            "auto_encrypt": self.auto_encrypt,
            "auto_retention": self.auto_retention,
            "retention_days": self.retention_days,
            "retention_keep_count": self.retention_keep_count,
            "next_backup": next_run.isoformat() if next_run else None,
            "jobs": jobs
        }

    async def trigger_manual_backup(self):
        """Trigger a backup immediately (outside of schedule)"""
        try:
            print("🔄 Triggering manual automatic backup...")
            await self._perform_automatic_backup()
        except Exception as e:
            print(f"❌ Manual backup trigger failed: {str(e)}")
            raise


# Convenience function to get scheduler instance
def get_advanced_backup_scheduler(db=None, backup_dir: str = "./backups") -> AdvancedBackupScheduler:
    """Get the global backup scheduler instance"""
    return AdvancedBackupScheduler.get_instance(db, backup_dir)
