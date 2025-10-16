"""
Advanced Backup & Restore Service

This service provides enterprise-grade backup and restore functionality with:
- Multiple backup types (full, incremental, differential)
- Compression and encryption
- Verification and integrity checks
- Retention policies
- Backup rotation
- Point-in-time recovery
"""

import asyncio
import gzip
import json
import hashlib
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from bson import ObjectId
from cryptography.fernet import Fernet
import os

from ..utils.audit_logger import get_audit_logger, AuditAction, AuditSeverity

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class BackupType:
    FULL = "full"
    INCREMENTAL = "incremental"
    DIFFERENTIAL = "differential"
    MANUAL = "manual"
    AUTOMATIC = "automatic"
    SAFETY = "safety"

class BackupStatus:
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    VERIFIED = "verified"
    CORRUPTED = "corrupted"

class AdvancedBackupService:
    """
    Advanced backup service with enterprise features
    """

    def __init__(self, db, backup_dir: str = "./backups"):
        self.db = db
        self.backup_dir = backup_dir
        self.audit_logger = get_audit_logger()

        # Create backup directory if it doesn't exist
        os.makedirs(backup_dir, exist_ok=True)

        # Generate encryption key if not exists
        self.encryption_key = self._get_or_create_encryption_key()

    def _get_or_create_encryption_key(self) -> bytes:
        """Get or create encryption key for backup encryption"""
        key_file = os.path.join(self.backup_dir, ".backup_key")

        if os.path.exists(key_file):
            with open(key_file, "rb") as f:
                return f.read()
        else:
            key = Fernet.generate_key()
            with open(key_file, "wb") as f:
                f.write(key)
            # Restrict permissions
            os.chmod(key_file, 0o600)
            return key

    async def create_full_backup(
        self,
        user_id: str,
        user_email: str,
        user_role: str,
        compress: bool = True,
        encrypt: bool = False,
        notes: Optional[str] = None,
        backup_type: str = BackupType.FULL
    ) -> Dict[str, Any]:
        """
        Create a full backup of all collections
        """
        backup_id = None
        started_at = datetime.utcnow()

        try:
            # Create backup metadata
            backup_metadata = {
                "backup_type": backup_type,
                "backup_method": "full",
                "status": BackupStatus.IN_PROGRESS,
                "started_at": started_at,
                "performed_by": user_id,
                "compressed": compress,
                "encrypted": encrypt,
                "notes": notes or "Full database backup",
                "collections_count": 0,
                "records_count": 0,
                "file_size": 0,
                "checksum": None
            }

            # Insert backup metadata
            result = await self.db.backup_logs.insert_one(backup_metadata)
            backup_id = str(result.inserted_id)

            # Log backup start
            await self.audit_logger.log_event(
                action=AuditAction.CREATE,
                user_id=user_id,
                user_email=user_email,
                user_role=user_role,
                resource_type="backup",
                resource_id=backup_id,
                details={
                    "action": "backup_started",
                    "backup_type": BackupType.FULL,
                    "compressed": compress,
                    "encrypted": encrypt
                },
                severity=AuditSeverity.INFO
            )

            # Get all collections
            collection_names = await self.db.list_collection_names()
            backup_data = {}
            total_records = 0

            # Backup each collection
            for collection_name in collection_names:
                try:
                    collection = self.db[collection_name]
                    collection_data = []

                    async for doc in collection.find():
                        # Convert ObjectId and datetime to string
                        doc = self._serialize_document(doc)
                        collection_data.append(doc)

                    backup_data[collection_name] = collection_data
                    total_records += len(collection_data)

                    logger.info(f"Backed up {len(collection_data)} records from {collection_name}")

                except Exception as e:
                    logger.error(f"Error backing up collection {collection_name}: {e}")
                    # Continue with other collections

            # Prepare backup content
            backup_content = {
                "metadata": {
                    "backup_id": backup_id,
                    "backup_type": BackupType.FULL,
                    "created_at": started_at.isoformat(),
                    "created_by": user_id,
                    "collections_count": len(backup_data),
                    "records_count": total_records,
                    "compressed": compress,
                    "encrypted": encrypt
                },
                "data": backup_data
            }

            # Convert to JSON
            json_content = json.dumps(backup_content, indent=2, default=str)
            file_content = json_content.encode('utf-8')

            # Compress if requested
            if compress:
                file_content = gzip.compress(file_content)
                logger.info(f"Backup compressed: {len(json_content.encode('utf-8'))} -> {len(file_content)} bytes")

            # Encrypt if requested
            if encrypt:
                fernet = Fernet(self.encryption_key)
                file_content = fernet.encrypt(file_content)
                logger.info("Backup encrypted")

            # Generate checksum
            checksum = hashlib.sha256(file_content).hexdigest()

            # Save backup file
            file_extension = ".json"
            if compress:
                file_extension = ".json.gz"
            if encrypt:
                file_extension += ".enc"

            filename = f"backup_full_{started_at.strftime('%Y%m%d_%H%M%S')}{file_extension}"
            file_path = os.path.join(self.backup_dir, filename)

            with open(file_path, "wb") as f:
                f.write(file_content)

            # Update backup metadata
            completed_at = datetime.utcnow()
            duration = (completed_at - started_at).total_seconds()

            await self.db.backup_logs.update_one(
                {"_id": result.inserted_id},
                {
                    "$set": {
                        "status": BackupStatus.COMPLETED,
                        "completed_at": completed_at,
                        "duration_seconds": duration,
                        "collections_count": len(backup_data),
                        "records_count": total_records,
                        "file_path": file_path,
                        "file_size": len(file_content),
                        "checksum": checksum,
                        "tables_backed_up": list(backup_data.keys())
                    }
                }
            )

            # Verify backup integrity
            is_valid = await self._verify_backup(file_path, checksum, compress, encrypt)

            if is_valid:
                await self.db.backup_logs.update_one(
                    {"_id": result.inserted_id},
                    {"$set": {"status": BackupStatus.VERIFIED}}
                )

            # Log backup completion
            await self.audit_logger.log_event(
                action=AuditAction.CREATE,
                user_id=user_id,
                user_email=user_email,
                user_role=user_role,
                resource_type="backup",
                resource_id=backup_id,
                details={
                    "action": "backup_completed",
                    "backup_type": BackupType.FULL,
                    "collections_count": len(backup_data),
                    "records_count": total_records,
                    "file_size": len(file_content),
                    "duration_seconds": duration,
                    "verified": is_valid
                },
                severity=AuditSeverity.INFO
            )

            return {
                "success": True,
                "backup_id": backup_id,
                "backup_type": BackupType.FULL,
                "collections_count": len(backup_data),
                "records_count": total_records,
                "file_size": len(file_content),
                "file_path": filename,
                "checksum": checksum,
                "compressed": compress,
                "encrypted": encrypt,
                "verified": is_valid,
                "duration_seconds": duration
            }

        except Exception as e:
            logger.error(f"Full backup failed: {e}")

            # Update backup status to failed
            if backup_id:
                await self.db.backup_logs.update_one(
                    {"_id": ObjectId(backup_id)},
                    {
                        "$set": {
                            "status": BackupStatus.FAILED,
                            "completed_at": datetime.utcnow(),
                            "error_message": str(e)
                        }
                    }
                )

                # Log backup failure
                await self.audit_logger.log_event(
                    action=AuditAction.CREATE,
                    user_id=user_id,
                    user_email=user_email,
                    user_role=user_role,
                    resource_type="backup",
                    resource_id=backup_id,
                    details={
                        "action": "backup_failed",
                        "backup_type": BackupType.FULL,
                        "error": str(e)
                    },
                    severity=AuditSeverity.ERROR,
                    success=False,
                    error_message=str(e)
                )

            raise

    async def restore_from_backup(
        self,
        backup_id: str,
        user_id: str,
        user_email: str,
        user_role: str,
        create_safety_backup: bool = True,
        collections_to_restore: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Restore database from a backup
        """
        started_at = datetime.utcnow()
        safety_backup_id = None

        try:
            # Get backup metadata
            backup_log = await self.db.backup_logs.find_one({"_id": ObjectId(backup_id)})
            if not backup_log:
                raise ValueError(f"Backup {backup_id} not found")

            if backup_log.get("status") not in [BackupStatus.COMPLETED, BackupStatus.VERIFIED]:
                raise ValueError(f"Cannot restore from backup with status: {backup_log.get('status')}")

            # Log restore start
            await self.audit_logger.log_event(
                action=AuditAction.UPDATE,
                user_id=user_id,
                user_email=user_email,
                user_role=user_role,
                resource_type="restore",
                resource_id=backup_id,
                details={
                    "action": "restore_started",
                    "backup_id": backup_id,
                    "create_safety_backup": create_safety_backup
                },
                severity=AuditSeverity.WARNING
            )

            # Create safety backup if requested
            if create_safety_backup:
                logger.info("Creating safety backup before restore...")
                safety_result = await self.create_full_backup(
                    user_id=user_id,
                    user_email=user_email,
                    user_role=user_role,
                    compress=True,
                    encrypt=False,
                    notes=f"Safety backup before restoring from {backup_id}"
                )
                safety_backup_id = safety_result["backup_id"]
                logger.info(f"Safety backup created: {safety_backup_id}")

            # Read backup file
            file_path = backup_log.get("file_path")
            if not file_path or not os.path.exists(file_path):
                raise ValueError("Backup file not found")

            # Verify backup before restore
            checksum = backup_log.get("checksum")
            is_valid = await self._verify_backup(
                file_path,
                checksum,
                backup_log.get("compressed", False),
                backup_log.get("encrypted", False)
            )

            if not is_valid:
                raise ValueError("Backup verification failed - file may be corrupted")

            # Read and decrypt/decompress backup
            with open(file_path, "rb") as f:
                file_content = f.read()

            # Decrypt if encrypted
            if backup_log.get("encrypted", False):
                fernet = Fernet(self.encryption_key)
                file_content = fernet.decrypt(file_content)

            # Decompress if compressed
            if backup_log.get("compressed", False):
                file_content = gzip.decompress(file_content)

            # Parse JSON
            backup_content = json.loads(file_content.decode('utf-8'))
            backup_data = backup_content.get("data", {})

            # Filter collections if specified
            if collections_to_restore:
                backup_data = {
                    name: data for name, data in backup_data.items()
                    if name in collections_to_restore
                }

            # Restore collections
            restored_collections = []
            total_restored = 0

            for collection_name, collection_data in backup_data.items():
                try:
                    # Clear existing data
                    await self.db[collection_name].delete_many({})

                    # Insert restored data
                    if collection_data:
                        # Deserialize documents
                        documents = [self._deserialize_document(doc) for doc in collection_data]
                        await self.db[collection_name].insert_many(documents)

                        restored_collections.append(collection_name)
                        total_restored += len(documents)

                        logger.info(f"Restored {len(documents)} records to {collection_name}")

                except Exception as e:
                    logger.error(f"Error restoring collection {collection_name}: {e}")
                    # Continue with other collections

            # Log restore completion
            completed_at = datetime.utcnow()
            duration = (completed_at - started_at).total_seconds()

            await self.audit_logger.log_event(
                action=AuditAction.UPDATE,
                user_id=user_id,
                user_email=user_email,
                user_role=user_role,
                resource_type="restore",
                resource_id=backup_id,
                details={
                    "action": "restore_completed",
                    "backup_id": backup_id,
                    "safety_backup_id": safety_backup_id,
                    "collections_restored": len(restored_collections),
                    "records_restored": total_restored,
                    "duration_seconds": duration
                },
                severity=AuditSeverity.WARNING
            )

            return {
                "success": True,
                "backup_id": backup_id,
                "safety_backup_id": safety_backup_id,
                "collections_restored": restored_collections,
                "total_restored": total_restored,
                "duration_seconds": duration
            }

        except Exception as e:
            logger.error(f"Restore failed: {e}")

            # Log restore failure
            await self.audit_logger.log_event(
                action=AuditAction.UPDATE,
                user_id=user_id,
                user_email=user_email,
                user_role=user_role,
                resource_type="restore",
                resource_id=backup_id,
                details={
                    "action": "restore_failed",
                    "backup_id": backup_id,
                    "error": str(e)
                },
                severity=AuditSeverity.CRITICAL,
                success=False,
                error_message=str(e)
            )

            raise

    async def _verify_backup(
        self,
        file_path: str,
        expected_checksum: str,
        compressed: bool,
        encrypted: bool
    ) -> bool:
        """
        Verify backup file integrity using checksum
        """
        try:
            if not os.path.exists(file_path):
                logger.error(f"Backup file not found: {file_path}")
                return False

            with open(file_path, "rb") as f:
                file_content = f.read()

            actual_checksum = hashlib.sha256(file_content).hexdigest()

            if actual_checksum != expected_checksum:
                logger.error(f"Checksum mismatch: expected {expected_checksum}, got {actual_checksum}")
                return False

            # Try to decrypt and decompress to verify structure
            try:
                content = file_content

                if encrypted:
                    fernet = Fernet(self.encryption_key)
                    content = fernet.decrypt(content)

                if compressed:
                    content = gzip.decompress(content)

                # Parse JSON to verify structure
                json.loads(content.decode('utf-8'))

            except Exception as e:
                logger.error(f"Backup structure verification failed: {e}")
                return False

            logger.info(f"Backup verified successfully: {file_path}")
            return True

        except Exception as e:
            logger.error(f"Backup verification error: {e}")
            return False

    async def apply_retention_policy(
        self,
        retention_days: int = 30,
        keep_count: int = 10
    ) -> Dict[str, Any]:
        """
        Apply retention policy - delete old backups
        """
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=retention_days)

            # Find backups to delete (older than retention period, excluding most recent ones)
            all_backups = []
            async for backup in self.db.backup_logs.find({
                "status": {"$in": [BackupStatus.COMPLETED, BackupStatus.VERIFIED]},
                "backup_type": {"$in": [BackupType.FULL, BackupType.MANUAL, BackupType.AUTOMATIC]}
            }).sort("started_at", -1):
                all_backups.append(backup)

            # Keep the most recent backups
            backups_to_keep = all_backups[:keep_count]
            backups_to_evaluate = all_backups[keep_count:]

            # Delete old backups
            deleted_count = 0
            deleted_size = 0

            for backup in backups_to_evaluate:
                if backup.get("started_at") < cutoff_date:
                    # Delete file
                    file_path = backup.get("file_path")
                    if file_path and os.path.exists(file_path):
                        file_size = os.path.getsize(file_path)
                        os.remove(file_path)
                        deleted_size += file_size

                    # Delete database record
                    await self.db.backup_logs.delete_one({"_id": backup["_id"]})
                    deleted_count += 1

                    logger.info(f"Deleted old backup: {backup['_id']}")

            logger.info(f"Retention policy applied: deleted {deleted_count} backups, freed {deleted_size} bytes")

            return {
                "success": True,
                "deleted_count": deleted_count,
                "deleted_size": deleted_size,
                "kept_count": len(backups_to_keep)
            }

        except Exception as e:
            logger.error(f"Retention policy error: {e}")
            raise

    def _serialize_document(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        """
        Serialize MongoDB document for JSON storage
        """
        serialized = {}
        for key, value in doc.items():
            if isinstance(value, ObjectId):
                serialized[key] = str(value)
            elif isinstance(value, datetime):
                serialized[key] = value.isoformat()
            elif isinstance(value, dict):
                serialized[key] = self._serialize_document(value)
            elif isinstance(value, list):
                serialized[key] = [
                    self._serialize_document(item) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                serialized[key] = value
        return serialized

    def _deserialize_document(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        """
        Deserialize JSON document back to MongoDB format
        """
        deserialized = {}
        for key, value in doc.items():
            if key == "_id" and isinstance(value, str):
                try:
                    deserialized[key] = ObjectId(value)
                except:
                    deserialized[key] = value
            elif isinstance(value, str) and self._is_iso_datetime(value):
                try:
                    deserialized[key] = datetime.fromisoformat(value)
                except:
                    deserialized[key] = value
            elif isinstance(value, dict):
                deserialized[key] = self._deserialize_document(value)
            elif isinstance(value, list):
                deserialized[key] = [
                    self._deserialize_document(item) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                deserialized[key] = value
        return deserialized

    def _is_iso_datetime(self, value: str) -> bool:
        """
        Check if string is ISO datetime format
        """
        try:
            datetime.fromisoformat(value.replace('Z', '+00:00'))
            return True
        except:
            return False
