#!/usr/bin/env python3
"""
Remove Duplicate Permissions - Delete underscore format permissions
when dot format version already exists
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
import os
from datetime import datetime

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"

# Mapping from underscore format to dot format
PERMISSION_MAPPING = {
    # CRUD operations
    "create_student": "student.create",
    "read_student": "student.read",
    "update_student": "student.update",
    "delete_student": "student.delete",
    "create_teacher": "teacher.create",
    "read_teacher": "teacher.read",
    "update_teacher": "teacher.update",
    "delete_teacher": "teacher.delete",
    "create_user": "user.create",
    "read_user": "user.read",
    "update_user": "user.update",
    "delete_user": "user.delete",
    "create_class": "class.create",
    "read_class": "class.read",
    "update_class": "class.update",
    "delete_class": "class.delete",
    "create_exam": "exam.create",
    "read_exam": "exam.read",
    "update_exam": "exam.update",
    "delete_exam": "exam.delete",
    "create_grade": "grade.create",
    "read_grade": "grade.read",
    "update_grade": "grade.update",
    "delete_grade": "grade.delete",
    "create_payment": "payment.create",
    "read_payment": "payment.read",
    "update_payment": "payment.update",
    "delete_payment": "payment.delete",
    "create_inventory": "inventory.create",
    "read_inventory": "inventory.read",
    "update_inventory": "inventory.update",
    "delete_inventory": "inventory.delete",
    "create_transport": "transport.create",
    "read_transport": "transport.read",
    "update_transport": "transport.update",
    "delete_transport": "transport.delete",
    "create_attendance": "attendance.create",
    "read_attendance": "attendance.read",
    "update_attendance": "attendance.update",
    "delete_attendance": "attendance.delete",
    "create_behavior_record": "behavior.create",
    "read_behavior_record": "behavior.read",
    "update_behavior_record": "behavior.update",
    "delete_behavior_record": "behavior.delete",

    # Management operations
    "assign_subjects": "subject.assign",
    "backup_restore": "backup.restore",
    "bulk_attendance": "attendance.bulk",
    "bulk_import_students": "student.import",
    "configure_attendance_settings": "attendance.configure",
    "database_cleanup": "system.cleanup",
    "export_data": "system.export",
    "generate_attendance_reports": "report.attendance",
    "manage_attendance_alerts": "attendance.alerts",
    "manage_branches": "branch.manage",
    "manage_notifications": "notification.manage",
    "manage_roles": "role.manage",
    "manage_superadmins": "user.manage_superadmins",
    "manage_system_roles": "role.manage_system",
    "process_refunds": "payment.refund",
    "send_messages": "message.send",
    "read_messages": "message.read",
    "system_reset": "system.reset",
    "system_settings": "system.settings",

    # Creation operations
    "create_announcements": "announcement.create",
    "create_reports": "report.create",

    # View operations
    "view_analytics": "analytics.view",
    "view_attendance_patterns": "attendance.patterns",
    "view_attendance_summary": "attendance.summary",
    "view_financial_reports": "report.financial",
    "view_logs": "system.logs",
    "view_reports": "report.view",
    "view_transcripts": "student.transcripts"
}

async def remove_duplicate_permissions():
    """Remove underscore format permissions when dot format exists"""

    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    permissions_collection = db.permissions
    roles_collection = db.roles
    cache_collection = db.permission_cache

    print("🗑️  REMOVING DUPLICATE PERMISSIONS")
    print("=" * 60)
    print(f"📅 Started at: {datetime.now().isoformat()}")
    print()

    # Step 1: Find all underscore permissions
    print("🔍 Step 1: Finding underscore-format permissions...")
    underscore_perms = await permissions_collection.find({
        "name": {"$regex": "^[^_.]*_[^_.]*$", "$options": "i"}
    }).to_list(None)

    print(f"   Found {len(underscore_perms)} underscore permissions")

    # Step 2: Identify duplicates (underscore + corresponding dot exists)
    print("\n🔍 Step 2: Identifying duplicates...")
    duplicates_to_remove = []
    existing_dot_perms = await permissions_collection.find({
        "name": {"$regex": "\\.", "$options": "i"}
    }).to_list(None)
    existing_dot_names = {p['name'] for p in existing_dot_perms}

    for perm in underscore_perms:
        old_name = perm['name']
        if old_name in PERMISSION_MAPPING:
            new_name = PERMISSION_MAPPING[old_name]
            if new_name in existing_dot_names:
                duplicates_to_remove.append(old_name)
                print(f"   • {old_name} (duplicate of {new_name})")

    print(f"\n📊 Duplicates to remove: {len(duplicates_to_remove)}")

    if len(duplicates_to_remove) == 0:
        print("✅ No duplicate permissions found!")
        client.close()
        return

    # Step 3: Update roles to remove references to underscore permissions
    print(f"\n🔧 Step 3: Updating role permissions...")
    updated_roles = 0

    roles = await roles_collection.find({}).to_list(None)
    for role in roles:
        role_updated = False
        old_permissions = role.get('permissions', [])
        new_permissions = []

        for perm in old_permissions:
            if isinstance(perm, str):
                if perm in duplicates_to_remove:
                    # Replace with dot format if mapping exists
                    if perm in PERMISSION_MAPPING:
                        new_permissions.append(PERMISSION_MAPPING[perm])
                        role_updated = True
                    # Skip if no mapping (remove the permission)
                else:
                    new_permissions.append(perm)
            else:
                new_permissions.append(str(perm))

        if role_updated:
            await roles_collection.update_one(
                {"_id": role["_id"]},
                {
                    "$set": {
                        "permissions": new_permissions,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            updated_roles += 1
            print(f"   Updated role: {role.get('name', 'Unknown')}")

    print(f"   Updated {updated_roles} roles")

    # Step 4: Remove the duplicate underscore permissions
    print(f"\n🗑️  Step 4: Removing duplicate permissions...")
    removed_count = 0

    for old_name in duplicates_to_remove:
        result = await permissions_collection.delete_one({"name": old_name})
        if result.deleted_count > 0:
            removed_count += 1
            print(f"   Removed: {old_name}")

    print(f"   Removed {removed_count} duplicate permissions")

    # Step 5: Clear permission cache
    print(f"\n🗑️  Step 5: Clearing permission cache...")
    cache_result = await cache_collection.delete_many({})
    print(f"   Cleared {cache_result.deleted_count} cache entries")

    # Step 6: Verification
    print(f"\n🔍 Step 6: Verification...")

    # Check remaining underscore permissions
    remaining_underscore = await permissions_collection.count_documents({
        "name": {"$regex": "^[^_.]*_[^_.]*$", "$options": "i"}
    })

    # Check total dot permissions
    total_dot = await permissions_collection.count_documents({
        "name": {"$regex": "\\.", "$options": "i"}
    })

    # Total permissions
    total_permissions = await permissions_collection.count_documents({})

    print(f"   Remaining underscore permissions: {remaining_underscore}")
    print(f"   Total dot permissions: {total_dot}")
    print(f"   Total permissions in database: {total_permissions}")

    # Show any remaining underscore permissions
    if remaining_underscore > 0:
        print(f"\n⚠️  Remaining underscore permissions:")
        remaining_perms = await permissions_collection.find({
            "name": {"$regex": "^[^_.]*_[^_.]*$", "$options": "i"}
        }).to_list(None)
        for perm in remaining_perms:
            print(f"   • {perm['name']}")

    # Summary
    print(f"\n📊 SUMMARY:")
    print(f"   Duplicate permissions removed: {removed_count}")
    print(f"   Roles updated: {updated_roles}")
    print(f"   Cache entries cleared: {cache_result.deleted_count}")
    print(f"   Remaining underscore permissions: {remaining_underscore}")
    print(f"   Total dot permissions: {total_dot}")

    if remaining_underscore == 0:
        print(f"\n✅ PERMISSION CLEANUP COMPLETED SUCCESSFULLY!")
        print(f"✅ All permissions are now in standard dot format!")
    else:
        print(f"\n⚠️  Some permissions still need manual intervention")

    print(f"\n💡 Users should refresh browser to get new permissions")

    client.close()

if __name__ == "__main__":
    asyncio.run(remove_duplicate_permissions())