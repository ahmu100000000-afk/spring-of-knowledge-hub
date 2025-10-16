"""
Advanced Backup & Restore Router

Provides enterprise-grade backup and restore endpoints with:
- Dynamic RBAC authorization
- Comprehensive audit logging
- Backup encryption and compression
- Verification and integrity checks
- Retention policies
"""

from fastapi import APIRouter, Depends, HTTPException, status, Response, Query
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from bson import ObjectId
import json
import os

from ..db import get_db
try:
    from ..utils.dynamic_rbac import get_current_user_permissions
except ImportError:
    from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from ..services.advanced_backup_service import AdvancedBackupService, BackupStatus, BackupType
from ..utils.audit_logger import get_audit_logger, AuditAction, AuditSeverity

router = APIRouter()

# Permission checker for backup operations
class BackupPermissionChecker:
    """Permission checker with admin role fallback for backup operations"""

    def __init__(self, permissions: List[str]):
        self.permissions = permissions

    async def __call__(
        self,
        current_user: dict = Depends(get_current_user_permissions),
        db = Depends(get_db)
    ) -> dict:
        """Check permissions with admin fallback"""
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required"
            )

        # Allow superadmin and superadmin roles
        user_role = current_user.get('role', '').lower()
        admin_roles = ['superadmin', 'super_super_admin', 'superadmin', 'super_admin']

        if user_role in admin_roles:
            return current_user

        # For non-admin users, check dynamic RBAC permissions
        user_permissions = set(current_user.get('permissions', []))
        required_permissions = set(self.permissions)

        missing = required_permissions - user_permissions
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Missing permissions: {', '.join(missing)}"
            )

        return current_user


@router.post("/create", response_model=Dict[str, Any])
async def create_backup(
    compress: bool = Query(True, description="Compress backup data"),
    encrypt: bool = Query(False, description="Encrypt backup data"),
    notes: Optional[str] = Query(None, description="Backup notes"),
    db = Depends(get_db),
    current_user: dict = Depends(BackupPermissionChecker(["backup.create", "backup.manage"]))
):
    """
    Create a full backup of the database

    Requires permission: backup.create or backup.manage
    """
    try:
        backup_service = AdvancedBackupService(db, backup_dir="./backups")

        result = await backup_service.create_full_backup(
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            compress=compress,
            encrypt=encrypt,
            notes=notes
        )

        return {
            "success": True,
            "message": "Backup created successfully",
            **result
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Backup creation failed: {str(e)}"
        )


@router.post("/restore/{backup_id}", response_model=Dict[str, Any])
async def restore_backup(
    backup_id: str,
    create_safety_backup: bool = Query(True, description="Create safety backup before restore"),
    collections: Optional[str] = Query(None, description="Comma-separated list of collections to restore (all if not specified)"),
    db = Depends(get_db),
    current_user: dict = Depends(BackupPermissionChecker(["backup.restore", "backup.manage"]))
):
    """
    Restore database from a backup

    Requires permission: backup.restore or backup.manage
    """
    try:
        backup_service = AdvancedBackupService(db, backup_dir="./backups")

        # Parse collections list if provided
        collections_to_restore = None
        if collections:
            collections_to_restore = [c.strip() for c in collections.split(",")]

        result = await backup_service.restore_from_backup(
            backup_id=backup_id,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            create_safety_backup=create_safety_backup,
            collections_to_restore=collections_to_restore
        )

        return {
            "success": True,
            "message": "Database restored successfully",
            **result
        }

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Restore failed: {str(e)}"
        )


@router.get("/list", response_model=Dict[str, Any])
async def list_backups(
    backup_type: Optional[str] = Query(None, description="Filter by backup type"),
    status_filter: Optional[str] = Query(None, description="Filter by status"),
    limit: int = Query(50, description="Maximum number of backups to return"),
    offset: int = Query(0, description="Number of backups to skip"),
    db = Depends(get_db),
    current_user: dict = Depends(BackupPermissionChecker(["backup.view", "backup.manage"]))
):
    """
    List all backups

    Requires permission: backup.view or backup.manage
    """
    try:
        # Build query
        query = {}
        if backup_type:
            query["backup_type"] = backup_type
        if status_filter:
            query["status"] = status_filter

        # Get total count
        total = await db.backup_logs.count_documents(query)

        # Get backups
        backups = []
        async for backup in db.backup_logs.find(query).sort("started_at", -1).skip(offset).limit(limit):
            backup_data = {
                "id": str(backup["_id"]),
                "backup_type": backup.get("backup_type"),
                "backup_method": backup.get("backup_method"),
                "status": backup.get("status"),
                "started_at": backup.get("started_at").isoformat() if backup.get("started_at") else None,
                "completed_at": backup.get("completed_at").isoformat() if backup.get("completed_at") else None,
                "duration_seconds": backup.get("duration_seconds"),
                "performed_by": backup.get("performed_by"),
                "collections_count": backup.get("collections_count"),
                "records_count": backup.get("records_count"),
                "file_size": backup.get("file_size"),
                "file_path": os.path.basename(backup.get("file_path", "")),
                "compressed": backup.get("compressed", False),
                "encrypted": backup.get("encrypted", False),
                "checksum": backup.get("checksum"),
                "notes": backup.get("notes"),
                "error_message": backup.get("error_message")
            }
            backups.append(backup_data)

        return {
            "success": True,
            "total": total,
            "limit": limit,
            "offset": offset,
            "backups": backups
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list backups: {str(e)}"
        )


@router.get("/stats", response_model=Dict[str, Any])
async def get_backup_stats(
    db = Depends(get_db),
    current_user: dict = Depends(BackupPermissionChecker(["backup.view", "backup.manage"]))
):
    """
    Get backup statistics

    Requires permission: backup.view or backup.manage
    """
    try:
        # Total backups
        total_backups = await db.backup_logs.count_documents({})

        # Backups by status
        completed_backups = await db.backup_logs.count_documents({"status": BackupStatus.COMPLETED})
        verified_backups = await db.backup_logs.count_documents({"status": BackupStatus.VERIFIED})
        failed_backups = await db.backup_logs.count_documents({"status": BackupStatus.FAILED})
        in_progress_backups = await db.backup_logs.count_documents({"status": BackupStatus.IN_PROGRESS})

        # Backups by type
        full_backups = await db.backup_logs.count_documents({"backup_type": BackupType.FULL})
        manual_backups = await db.backup_logs.count_documents({"backup_type": BackupType.MANUAL})
        automatic_backups = await db.backup_logs.count_documents({"backup_type": BackupType.AUTOMATIC})

        # Latest backup
        latest_backup = await db.backup_logs.find_one(
            {"status": {"$in": [BackupStatus.COMPLETED, BackupStatus.VERIFIED]}},
            sort=[("completed_at", -1)]
        )

        latest_backup_info = None
        if latest_backup:
            latest_backup_info = {
                "id": str(latest_backup["_id"]),
                "backup_type": latest_backup.get("backup_type"),
                "completed_at": latest_backup.get("completed_at").isoformat() if latest_backup.get("completed_at") else None,
                "file_size": latest_backup.get("file_size"),
                "records_count": latest_backup.get("records_count")
            }

        # Calculate total storage used
        total_storage = 0
        async for backup in db.backup_logs.find({"status": {"$in": [BackupStatus.COMPLETED, BackupStatus.VERIFIED]}}):
            total_storage += backup.get("file_size", 0)

        # Calculate backups in last 7 days
        from datetime import datetime, timedelta
        seven_days_ago = datetime.utcnow() - timedelta(days=7)
        backups_last_7_days = await db.backup_logs.count_documents({
            "completed_at": {"$gte": seven_days_ago},
            "status": {"$in": [BackupStatus.COMPLETED, BackupStatus.VERIFIED]}
        })

        return {
            "success": True,
            "total_backups": total_backups,
            "backups_last_7_days": backups_last_7_days,
            "by_status": {
                "completed": completed_backups,
                "verified": verified_backups,
                "failed": failed_backups,
                "in_progress": in_progress_backups
            },
            "by_type": {
                "full": full_backups,
                "manual": manual_backups,
                "automatic": automatic_backups
            },
            "latest_backup": latest_backup_info,
            "total_storage_bytes": total_storage
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get backup stats: {str(e)}"
        )


@router.delete("/{backup_id}", response_model=Dict[str, Any])
async def delete_backup(
    backup_id: str,
    db = Depends(get_db),
    current_user: dict = Depends(BackupPermissionChecker(["backup.delete", "backup.manage"]))
):
    """
    Delete a backup

    Requires permission: backup.delete or backup.manage
    """
    audit_logger = get_audit_logger()

    try:
        # Get backup
        backup = await db.backup_logs.find_one({"_id": ObjectId(backup_id)})
        if not backup:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Backup not found"
            )

        # Delete file if exists
        file_path = backup.get("file_path")
        if file_path and os.path.exists(file_path):
            os.remove(file_path)

        # Delete database record
        await db.backup_logs.delete_one({"_id": ObjectId(backup_id)})

        # Log deletion
        await audit_logger.log_event(
            action=AuditAction.DELETE,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            resource_type="backup",
            resource_id=backup_id,
            details={
                "action": "backup_deleted",
                "backup_type": backup.get("backup_type"),
                "file_size": backup.get("file_size")
            },
            severity=AuditSeverity.WARNING
        )

        return {
            "success": True,
            "message": "Backup deleted successfully"
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete backup: {str(e)}"
        )


@router.post("/retention/apply", response_model=Dict[str, Any])
async def apply_retention_policy(
    retention_days: int = Query(30, description="Keep backups newer than this many days"),
    keep_count: int = Query(10, description="Always keep at least this many recent backups"),
    db = Depends(get_db),
    current_user: dict = Depends(BackupPermissionChecker(["backup.manage"]))
):
    """
    Apply retention policy to delete old backups

    Requires permission: backup.manage
    """
    try:
        backup_service = AdvancedBackupService(db, backup_dir="./backups")

        result = await backup_service.apply_retention_policy(
            retention_days=retention_days,
            keep_count=keep_count
        )

        # Log retention policy application
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action=AuditAction.DELETE,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            resource_type="backup",
            resource_id="retention_policy",
            details={
                "action": "retention_policy_applied",
                "retention_days": retention_days,
                "keep_count": keep_count,
                "deleted_count": result["deleted_count"],
                "deleted_size": result["deleted_size"]
            },
            severity=AuditSeverity.INFO
        )

        return {
            "success": True,
            "message": "Retention policy applied successfully",
            **result
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to apply retention policy: {str(e)}"
        )


@router.get("/download/{backup_id}", response_class=Response)
async def download_backup(
    backup_id: str,
    db = Depends(get_db),
    current_user: dict = Depends(BackupPermissionChecker(["backup.download", "backup.manage"]))
):
    """
    Download backup file

    Requires permission: backup.download or backup.manage
    """
    try:
        # Get backup
        backup = await db.backup_logs.find_one({"_id": ObjectId(backup_id)})
        if not backup:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Backup not found"
            )

        if backup.get("status") not in [BackupStatus.COMPLETED, BackupStatus.VERIFIED]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot download incomplete or failed backup"
            )

        file_path = backup.get("file_path")
        if not file_path or not os.path.exists(file_path):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Backup file not found"
            )

        # Read file
        with open(file_path, "rb") as f:
            file_content = f.read()

        # Log download
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action=AuditAction.READ,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            resource_type="backup",
            resource_id=backup_id,
            details={
                "action": "backup_downloaded",
                "file_size": len(file_content)
            },
            severity=AuditSeverity.INFO
        )

        # Return file
        return Response(
            content=file_content,
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": f"attachment; filename={os.path.basename(file_path)}",
                "Content-Length": str(len(file_content))
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to download backup: {str(e)}"
        )


@router.post("/verify/{backup_id}", response_model=Dict[str, Any])
async def verify_backup(
    backup_id: str,
    db = Depends(get_db),
    current_user: dict = Depends(BackupPermissionChecker(["backup.verify", "backup.manage"]))
):
    """
    Verify backup integrity

    Requires permission: backup.verify or backup.manage
    """
    try:
        # Get backup
        backup = await db.backup_logs.find_one({"_id": ObjectId(backup_id)})
        if not backup:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Backup not found"
            )

        file_path = backup.get("file_path")
        checksum = backup.get("checksum")
        compressed = backup.get("compressed", False)
        encrypted = backup.get("encrypted", False)

        if not file_path or not checksum:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Backup metadata incomplete"
            )

        # Verify backup
        backup_service = AdvancedBackupService(db, backup_dir="./backups")
        is_valid = await backup_service._verify_backup(file_path, checksum, compressed, encrypted)

        # Update status
        new_status = BackupStatus.VERIFIED if is_valid else BackupStatus.CORRUPTED
        await db.backup_logs.update_one(
            {"_id": ObjectId(backup_id)},
            {"$set": {"status": new_status, "verified_at": datetime.utcnow()}}
        )

        # Log verification
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action=AuditAction.READ,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            resource_type="backup",
            resource_id=backup_id,
            details={
                "action": "backup_verified",
                "is_valid": is_valid,
                "new_status": new_status
            },
            severity=AuditSeverity.INFO if is_valid else AuditSeverity.WARNING
        )

        return {
            "success": True,
            "is_valid": is_valid,
            "status": new_status,
            "message": "Backup verified successfully" if is_valid else "Backup verification failed - file may be corrupted"
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to verify backup: {str(e)}"
        )


# Automatic Backup Scheduler Endpoints

@router.get("/scheduler/status", response_model=Dict[str, Any])
async def get_scheduler_status(
    current_user: dict = Depends(BackupPermissionChecker(["backup.view", "backup.manage"]))
):
    """
    Get automatic backup scheduler status

    Requires permission: backup.view or backup.manage
    """
    try:
        from ..services.advanced_backup_scheduler import get_advanced_backup_scheduler

        scheduler = get_advanced_backup_scheduler()
        status_info = scheduler.get_status()

        return {
            "success": True,
            **status_info
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get scheduler status: {str(e)}"
        )


@router.post("/scheduler/start", response_model=Dict[str, Any])
async def start_scheduler(
    current_user: dict = Depends(BackupPermissionChecker(["backup.manage"]))
):
    """
    Start the automatic backup scheduler

    Requires permission: backup.manage
    """
    try:
        from ..services.advanced_backup_scheduler import get_advanced_backup_scheduler

        scheduler = get_advanced_backup_scheduler()

        if scheduler.is_running():
            return {
                "success": False,
                "message": "Scheduler is already running"
            }

        await scheduler.start()

        # Log scheduler start
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action=AuditAction.UPDATE,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            resource_type="backup_scheduler",
            resource_id="scheduler",
            details={"action": "scheduler_started"},
            severity=AuditSeverity.INFO
        )

        return {
            "success": True,
            "message": "Backup scheduler started successfully"
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start scheduler: {str(e)}"
        )


@router.post("/scheduler/stop", response_model=Dict[str, Any])
async def stop_scheduler(
    current_user: dict = Depends(BackupPermissionChecker(["backup.manage"]))
):
    """
    Stop the automatic backup scheduler

    Requires permission: backup.manage
    """
    try:
        from ..services.advanced_backup_scheduler import get_advanced_backup_scheduler

        scheduler = get_advanced_backup_scheduler()

        if not scheduler.is_running():
            return {
                "success": False,
                "message": "Scheduler is not running"
            }

        await scheduler.stop()

        # Log scheduler stop
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action=AuditAction.UPDATE,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            resource_type="backup_scheduler",
            resource_id="scheduler",
            details={"action": "scheduler_stopped"},
            severity=AuditSeverity.WARNING
        )

        return {
            "success": True,
            "message": "Backup scheduler stopped successfully"
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to stop scheduler: {str(e)}"
        )


@router.post("/scheduler/trigger", response_model=Dict[str, Any])
async def trigger_backup_now(
    current_user: dict = Depends(BackupPermissionChecker(["backup.manage"]))
):
    """
    Trigger an automatic backup immediately (outside of schedule)

    Requires permission: backup.manage
    """
    try:
        from ..services.advanced_backup_scheduler import get_advanced_backup_scheduler

        scheduler = get_advanced_backup_scheduler()
        await scheduler.trigger_manual_backup()

        # Log manual trigger
        audit_logger = get_audit_logger()
        await audit_logger.log_event(
            action=AuditAction.CREATE,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            resource_type="backup",
            resource_id="manual_trigger",
            details={"action": "manual_backup_triggered"},
            severity=AuditSeverity.INFO
        )

        return {
            "success": True,
            "message": "Automatic backup triggered successfully"
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to trigger backup: {str(e)}"
        )
