#!/usr/bin/env python3
"""
Standardize Permission Format - Convert underscore permissions to dot format
Removes all underscore-format permissions and converts them to dot format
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
    "assign_students": "student.assign",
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

async def standardize_permissions():
    """Convert all underscore permissions to dot format"""

    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    permissions_collection = db.permissions
    roles_collection = db.roles
    cache_collection = db.permission_cache
    user_roles_collection = db.user_role_assignments

    print("🔄 STANDARDIZING PERMISSION FORMAT")
    print("=" * 60)
    print(f"📅 Started at: {datetime.now().isoformat()}")
    print()

    # Step 1: Find all underscore permissions
    print("🔍 Step 1: Finding underscore-format permissions...")
    underscore_perms = await permissions_collection.find({
        "name": {"$regex": "^[^_.]*_[^_.]*$", "$options": "i"}
    }).to_list(None)

    print(f"   Found {len(underscore_perms)} underscore permissions")

    # Step 2: Create mapping and identify conversions
    print("\n📋 Step 2: Creating conversion mapping...")
    conversion_map = {}
    conversions_needed = 0

    for perm in underscore_perms:
        old_name = perm['name']
        if old_name in PERMISSION_MAPPING:
            new_name = PERMISSION_MAPPING[old_name]
            conversion_map[old_name] = new_name
            conversions_needed += 1
            print(f"   • {old_name} → {new_name}")
        else:
            # Auto-generate mapping for unknown permissions
            if '_' in old_name:
                parts = old_name.split('_', 1)
                if len(parts) == 2:
                    new_name = f"{parts[1]}.{parts[0]}"
                    conversion_map[old_name] = new_name
                    conversions_needed += 1
                    print(f"   • {old_name} → {new_name} (auto-generated)")

    print(f"\n📊 Total conversions needed: {conversions_needed}")

    if conversions_needed == 0:
        print("✅ No permissions need conversion!")
        client.close()
        return

    # Step 3: Check for conflicts with existing dot permissions
    print("\n⚠️  Step 3: Checking for conflicts...")
    conflicts = []
    existing_dot_perms = await permissions_collection.find({
        "name": {"$regex": "\\.", "$options": "i"}
    }).to_list(None)
    existing_dot_names = {p['name'] for p in existing_dot_perms}

    for old_name, new_name in conversion_map.items():
        if new_name in existing_dot_names:
            conflicts.append((old_name, new_name))

    if conflicts:
        print(f"❌ Found {len(conflicts)} conflicts:")
        for old_name, new_name in conflicts:
            print(f"   • {old_name} → {new_name} (already exists)")
        print("\n⚠️  Manual resolution required for conflicts!")
        # For now, skip conflicts
        for old_name, new_name in conflicts:
            del conversion_map[old_name]
        conversions_needed = len(conversion_map)

    if conversions_needed == 0:
        print("✅ All permissions are already standardized!")
        client.close()
        return

    # Step 4: Update permissions collection
    print(f"\n🔧 Step 4: Updating permissions collection...")
    updated_permissions = 0

    for old_name, new_name in conversion_map.items():
        result = await permissions_collection.update_one(
            {"name": old_name},
            {
                "$set": {
                    "name": new_name,
                    "updated_at": datetime.utcnow()
                }
            }
        )
        if result.modified_count > 0:
            updated_permissions += 1

    print(f"   Updated {updated_permissions} permissions")

    # Step 5: Update all roles that reference the old permissions
    print(f"\n🔧 Step 5: Updating role permissions...")
    updated_roles = 0

    roles = await roles_collection.find({}).to_list(None)
    for role in roles:
        role_updated = False
        old_permissions = role.get('permissions', [])
        new_permissions = []

        for perm in old_permissions:
            if isinstance(perm, str):
                if perm in conversion_map:
                    new_permissions.append(conversion_map[perm])
                    role_updated = True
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

    # Step 6: Clear permission cache
    print(f"\n🗑️  Step 6: Clearing permission cache...")
    cache_result = await cache_collection.delete_many({})
    print(f"   Cleared {cache_result.deleted_count} cache entries")

    # Step 7: Verification
    print(f"\n🔍 Step 7: Verification...")

    # Check remaining underscore permissions
    remaining_underscore = await permissions_collection.count_documents({
        "name": {"$regex": "^[^_.]*_[^_.]*$", "$options": "i"}
    })

    # Check total dot permissions
    total_dot = await permissions_collection.count_documents({
        "name": {"$regex": "\\.", "$options": "i"}
    })

    print(f"   Remaining underscore permissions: {remaining_underscore}")
    print(f"   Total dot permissions: {total_dot}")

    # Summary
    print(f"\n📊 SUMMARY:")
    print(f"   Permissions updated: {updated_permissions}")
    print(f"   Roles updated: {updated_roles}")
    print(f"   Cache entries cleared: {cache_result.deleted_count}")
    print(f"   Remaining underscore permissions: {remaining_underscore}")

    if remaining_underscore == 0:
        print(f"\n✅ PERMISSION STANDARDIZATION COMPLETED SUCCESSFULLY!")
    else:
        print(f"\n⚠️  Some permissions still need manual intervention")

    print(f"\n💡 Users should refresh browser to get new permissions")

    client.close()

if __name__ == "__main__":
    asyncio.run(standardize_permissions())