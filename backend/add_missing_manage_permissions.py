#!/usr/bin/env python3
"""
Add missing .manage permissions to superadmin role
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
import os
from datetime import datetime

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"

async def add_missing_manage_permissions():
    """Add all missing .manage permissions to superadmin role"""

    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    roles_collection = db.roles
    cache_collection = db.permission_cache

    print("🔄 Adding missing .manage permissions to superadmin role\n")

    # Get superadmin role
    superadmin = await roles_collection.find_one({"name": "superadmin"})

    if not superadmin:
        print("❌ Superadmin role not found!")
        client.close()
        return

    current_perms = set(superadmin.get('permissions', []))
    print(f"Current permissions: {len(current_perms)}")

    # Missing .manage permissions
    missing_manage = [
        "assign_students.manage",
        "assign_subjects.manage",
        "backup_restore.manage",
        "bulk_attendance.manage",
        "bulk_import_students.manage",
        "configure_attendance_settings.manage",
        "database_cleanup.manage",
        "export_data.manage",
        "generate_attendance_reports.manage",
        "role.manage",
        "system_reset.manage"
    ]

    print(f"\n📋 Missing .manage permissions ({len(missing_manage)}):")
    for perm in missing_manage:
        print(f"   • {perm}")

    # Add missing permissions
    new_perms = current_perms.union(set(missing_manage))

    print(f"\n📊 Summary:")
    print(f"   Before: {len(current_perms)} permissions")
    print(f"   Adding: {len(missing_manage)} permissions")
    print(f"   After:  {len(new_perms)} permissions")

    # Update the role
    result = await roles_collection.update_one(
        {"name": "superadmin"},
        {
            "$set": {
                "permissions": sorted(list(new_perms)),
                "updated_at": datetime.utcnow()
            }
        }
    )

    if result.modified_count > 0:
        print(f"\n✅ Superadmin role updated successfully!")
    else:
        print(f"\n⚠️  No changes made")

    # Clear permission cache
    print(f"\n🔄 Clearing permission cache...")
    deleted = await cache_collection.delete_many({})
    print(f"   Cleared {deleted.deleted_count} cache entries")

    # Verify
    print(f"\n🔍 Verifying update...")
    updated_role = await roles_collection.find_one({"name": "superadmin"})
    updated_perms = updated_role.get('permissions', [])

    manage_count = sum(1 for p in updated_perms if '.manage' in p)
    print(f"   Total permissions: {len(updated_perms)}")
    print(f"   .manage permissions: {manage_count}")

    # Show all .manage permissions
    all_manage = sorted([p for p in updated_perms if '.manage' in p])
    print(f"\n📋 All .manage permissions ({len(all_manage)}):")
    for perm in all_manage:
        print(f"   • {perm}")

    print(f"\n{'='*60}")
    print(f"✅ Update complete!")
    print(f"{'='*60}")
    print(f"\n💡 Users should refresh browser to get new permissions")

    client.close()

if __name__ == "__main__":
    asyncio.run(add_missing_manage_permissions())
