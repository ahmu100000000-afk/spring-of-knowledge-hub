#!/usr/bin/env python3
"""
Add missing CRUD permissions to ensure all resources have complete permission sets
Each resource should have: create, read, update, delete, and manage
"""

import sys
import os
import asyncio
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "spring_of_knowledge")

# Permissions to add for each incomplete resource
MISSING_PERMISSIONS = {
    # Announcement - currently only has .manage
    "announcement.create": {
        "resource": "announcement",
        "action": "create",
        "description": "Create announcements"
    },
    "announcement.read": {
        "resource": "announcement",
        "action": "read",
        "description": "View announcements"
    },
    "announcement.update": {
        "resource": "announcement",
        "action": "update",
        "description": "Update announcements"
    },
    "announcement.delete": {
        "resource": "announcement",
        "action": "delete",
        "description": "Delete announcements"
    },

    # Attendance - currently only has .read
    "attendance.create": {
        "resource": "attendance",
        "action": "create",
        "description": "Record attendance"
    },
    "attendance.update": {
        "resource": "attendance",
        "action": "update",
        "description": "Update attendance records"
    },
    "attendance.delete": {
        "resource": "attendance",
        "action": "delete",
        "description": "Delete attendance records"
    },
    "attendance.manage": {
        "resource": "attendance",
        "action": "manage",
        "description": "Full attendance management (grants all CRUD)"
    },

    # Backup - currently only has .manage
    "backup.create": {
        "resource": "backup",
        "action": "create",
        "description": "Create backups"
    },
    "backup.read": {
        "resource": "backup",
        "action": "read",
        "description": "View backups"
    },
    "backup.update": {
        "resource": "backup",
        "action": "update",
        "description": "Update backup settings"
    },
    "backup.delete": {
        "resource": "backup",
        "action": "delete",
        "description": "Delete backups"
    },

    # Class - missing create and delete
    "class.create": {
        "resource": "class",
        "action": "create",
        "description": "Create classes"
    },
    "class.delete": {
        "resource": "class",
        "action": "delete",
        "description": "Delete classes"
    },

    # Exam - currently only has .read
    "exam.create": {
        "resource": "exam",
        "action": "create",
        "description": "Create exams"
    },
    "exam.update": {
        "resource": "exam",
        "action": "update",
        "description": "Update exams"
    },
    "exam.delete": {
        "resource": "exam",
        "action": "delete",
        "description": "Delete exams"
    },
    "exam.manage": {
        "resource": "exam",
        "action": "manage",
        "description": "Full exam management (grants all CRUD)"
    },

    # Grade - missing delete
    "grade.delete": {
        "resource": "grade",
        "action": "delete",
        "description": "Delete grades"
    },

    # Notification - currently only has .manage
    "notification.create": {
        "resource": "notification",
        "action": "create",
        "description": "Create notifications"
    },
    "notification.read": {
        "resource": "notification",
        "action": "read",
        "description": "View notifications"
    },
    "notification.update": {
        "resource": "notification",
        "action": "update",
        "description": "Update notifications"
    },
    "notification.delete": {
        "resource": "notification",
        "action": "delete",
        "description": "Delete notifications"
    },

    # Report - missing update and delete
    "report.update": {
        "resource": "report",
        "action": "update",
        "description": "Update reports"
    },
    "report.delete": {
        "resource": "report",
        "action": "delete",
        "description": "Delete reports"
    },
}


async def add_missing_permissions(db):
    """Add missing CRUD permissions"""
    print("\n" + "="*80)
    print("📋 ADDING MISSING CRUD PERMISSIONS")
    print("="*80)

    permissions_collection = db.permissions
    created_count = 0
    skipped_count = 0

    for perm_name, perm_data in MISSING_PERMISSIONS.items():
        existing = await permissions_collection.find_one({"name": perm_name})

        if existing:
            print(f"  ⏭️  Already exists: {perm_name}")
            skipped_count += 1
        else:
            # Create new permission
            permission = {
                "name": perm_name,
                "resource": perm_data["resource"],
                "action": perm_data["action"],
                "description": perm_data["description"],
                "is_active": True,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }
            await permissions_collection.insert_one(permission)
            print(f"  ✅ Created: {perm_name}")
            created_count += 1

    total_perms = await permissions_collection.count_documents({"is_active": True})

    print(f"\n📊 Summary:")
    print(f"   ✅ Created: {created_count}")
    print(f"   ⏭️  Skipped: {skipped_count}")
    print(f"   💾 Total Active Permissions: {total_perms}")

    return created_count


async def update_code_permission_enum():
    """Print instructions to update code"""
    print("\n" + "="*80)
    print("📝 CODE UPDATE REQUIRED")
    print("="*80)
    print("""
You need to add these permissions to app/utils/rbac.py Permission enum:

# Announcement Management (Complete CRUD)
CREATE_ANNOUNCEMENT = "announcement.create"
READ_ANNOUNCEMENT = "announcement.read"
UPDATE_ANNOUNCEMENT = "announcement.update"
DELETE_ANNOUNCEMENT = "announcement.delete"
# MANAGE_ANNOUNCEMENT already exists

# Attendance Management (Complete CRUD)
CREATE_ATTENDANCE = "attendance.create"
# READ_ATTENDANCE already exists
UPDATE_ATTENDANCE = "attendance.update"
DELETE_ATTENDANCE = "attendance.delete"
MANAGE_ATTENDANCE = "attendance.manage"

# Backup Management (Complete CRUD)
CREATE_BACKUP = "backup.create"
READ_BACKUP = "backup.read"
UPDATE_BACKUP = "backup.update"
DELETE_BACKUP = "backup.delete"
# MANAGE_BACKUP already exists

# Class Management (Complete CRUD)
CREATE_CLASS = "class.create"
# READ_CLASS already exists
# UPDATE_CLASS already exists
DELETE_CLASS = "class.delete"
# MANAGE_CLASS already exists

# Exam Management (Complete CRUD)
CREATE_EXAM = "exam.create"
# READ_EXAM already exists
UPDATE_EXAM = "exam.update"
DELETE_EXAM = "exam.delete"
MANAGE_EXAM = "exam.manage"

# Grade Management (Complete CRUD)
# CREATE_GRADE already exists
# READ_GRADE already exists
# UPDATE_GRADE already exists
DELETE_GRADE = "grade.delete"
# MANAGE_GRADE already exists

# Notification Management (Complete CRUD)
CREATE_NOTIFICATION = "notification.create"
READ_NOTIFICATION = "notification.read"
UPDATE_NOTIFICATION = "notification.update"
DELETE_NOTIFICATION = "notification.delete"
# MANAGE_NOTIFICATION already exists

# Report Management (Complete CRUD)
# CREATE_REPORT already exists
# READ_REPORT already exists
UPDATE_REPORT = "report.update"
DELETE_REPORT = "report.delete"
# MANAGE_REPORT already exists
# EXPORT_REPORT already exists
# VIEW_FINANCIAL_REPORTS already exists
    """)


async def verify_completion(db):
    """Verify all resources now have complete CRUD"""
    print("\n" + "="*80)
    print("✅ VERIFICATION")
    print("="*80)

    all_perms = await db.permissions.find({'is_active': True}).to_list(None)

    # Group by resource
    by_resource = {}
    for perm in all_perms:
        resource = perm['resource']
        if resource not in by_resource:
            by_resource[resource] = []
        by_resource[resource].append(perm['name'])

    # CRUD actions we expect (excluding special resources)
    crud_actions = ['create', 'read', 'update', 'delete', 'manage']

    # Special resources that don't need full CRUD
    special_resources = [
        'database_cleanup',  # Only has .cleanup action
        'manage_superadmins',  # Only has .manage_superadmins action
        'system_settings',  # Only has .settings action
        'view_reports'  # Only has .view action (legacy)
    ]

    incomplete = []
    complete = []

    for resource in sorted(by_resource.keys()):
        if resource in special_resources:
            continue

        perms = by_resource[resource]
        actions = set()
        for perm in perms:
            if '.' in perm:
                action = perm.split('.', 1)[1]
                actions.add(action)

        missing = [crud for crud in crud_actions if f'{resource}.{crud}' not in perms]

        if missing:
            incomplete.append(f"{resource} (missing: {', '.join(missing)})")
        else:
            complete.append(resource)

    print(f"\n✅ Complete Resources ({len(complete)}):")
    for res in complete:
        print(f"  • {res}")

    if incomplete:
        print(f"\n⚠️  Still Incomplete ({len(incomplete)}):")
        for res in incomplete:
            print(f"  • {res}")
    else:
        print(f"\n✅ ALL resources have complete CRUD + .manage permissions!")

    print(f"\nℹ️  Special Resources (don't need full CRUD):")
    for res in special_resources:
        if res in by_resource:
            perms = by_resource[res]
            print(f"  • {res}: {perms}")


async def main():
    """Main execution"""
    print("\n")
    print("="*80)
    print("🚀 ADDING MISSING CRUD PERMISSIONS")
    print("="*80)
    print(f"📅 Started at: {datetime.utcnow().isoformat()}")

    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    try:
        # Step 1: Add missing permissions to MongoDB
        created = await add_missing_permissions(db)

        # Step 2: Show code update instructions
        if created > 0:
            await update_code_permission_enum()

        # Step 3: Verify
        await verify_completion(db)

        print(f"\n📅 Completed at: {datetime.utcnow().isoformat()}")
        print("\n" + "="*80)
        if created > 0:
            print("✨ MISSING PERMISSIONS ADDED TO MONGODB!")
            print("="*80)
            print(f"\n⚠️  NEXT STEP: Update app/utils/rbac.py with {created} new Permission enum entries")
            print("    (See CODE UPDATE REQUIRED section above)")
        else:
            print("✅ NO MISSING PERMISSIONS FOUND - ALL COMPLETE!")
            print("="*80)

        return True

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        client.close()


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
