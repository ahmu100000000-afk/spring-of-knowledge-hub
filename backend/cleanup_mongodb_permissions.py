#!/usr/bin/env python3
"""
Clean up MongoDB by removing all unused permissions.
Only keep the 25 permissions that are actively used in the codebase.
"""

import sys
import os
import asyncio
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "school_management")

# List of the 25 permissions to KEEP (all others will be deleted)
PERMISSIONS_TO_KEEP = [
    # User Management (4)
    "user.create",
    "user.read",
    "user.update",
    "user.delete",

    # Student Management (4)
    "student.create",
    "student.read",
    "student.update",
    "student.delete",

    # Class Management (2)
    "class.read",
    "class.update",

    # Teacher Management (1)
    "teacher.read",

    # Attendance (1)
    "attendance.read",

    # Payment Management (4)
    "payment.create",
    "payment.read",
    "payment.update",
    "payment.delete",

    # Grades (3)
    "grade.create",
    "grade.read",
    "grade.update",

    # Exams (1)
    "exam.read",

    # Reports (2)
    "report.view",
    "report.financial",

    # System (2)
    "system.settings",
    "system.cleanup",

    # Superadmin (1)
    "user.manage_superadmins",
]


async def cleanup_permissions(db):
    """Remove all permissions except the ones we want to keep."""
    print("\n" + "="*70)
    print("🧹 CLEANING UP MONGODB PERMISSIONS")
    print("="*70)

    permissions_collection = db.permissions

    # Get total count before cleanup
    total_before = await permissions_collection.count_documents({})
    print(f"\n📊 Permissions before cleanup: {total_before}")

    # Delete all permissions NOT in our keep list
    result = await permissions_collection.delete_many({
        "name": {"$nin": PERMISSIONS_TO_KEEP}
    })

    print(f"🗑️  Removed {result.deleted_count} unused permissions")

    # Get total count after cleanup
    total_after = await permissions_collection.count_documents({})
    print(f"✅ Permissions after cleanup: {total_after}")

    # List remaining permissions
    print(f"\n📋 Remaining permissions:")
    remaining = await permissions_collection.find({}).sort("name", 1).to_list(None)
    for perm in remaining:
        print(f"   ✓ {perm['name']}")

    return result.deleted_count


async def cleanup_role_permissions(db):
    """Update all roles to only include valid permissions."""
    print("\n" + "="*70)
    print("👥 UPDATING ROLE PERMISSIONS")
    print("="*70)

    roles_collection = db.roles
    updated_count = 0

    # Get all roles
    roles = await roles_collection.find({}).to_list(None)

    for role in roles:
        old_perms = role.get("permissions", [])
        # Filter to only keep valid permissions
        new_perms = [p for p in old_perms if p in PERMISSIONS_TO_KEEP]

        if len(old_perms) != len(new_perms):
            # Update role with cleaned permissions
            await roles_collection.update_one(
                {"_id": role["_id"]},
                {
                    "$set": {
                        "permissions": new_perms,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            removed = len(old_perms) - len(new_perms)
            print(f"  📝 {role['name']:30} {len(old_perms):3} → {len(new_perms):3} permissions (-{removed})")
            updated_count += 1
        else:
            print(f"  ⏭️  {role['name']:30} {len(new_perms):3} permissions (no change)")

    print(f"\n📊 Updated {updated_count} roles")
    return updated_count


async def print_final_summary(db):
    """Print final summary."""
    print("\n" + "="*70)
    print("📊 FINAL CLEANUP SUMMARY")
    print("="*70)

    # Count permissions
    total_perms = await db.permissions.count_documents({})
    print(f"\n🔹 Total Permissions: {total_perms}")

    # Count resources
    resources = set()
    async for perm in db.permissions.find():
        resources.add(perm["resource"])

    print(f"🔹 Resources: {len(resources)}")
    for resource in sorted(resources):
        count = await db.permissions.count_documents({"resource": resource})
        print(f"   • {resource:15} {count} permissions")

    # Count roles
    total_roles = await db.roles.count_documents({})
    print(f"\n🔹 Total Roles: {total_roles}")

    # Show roles with permission counts
    print(f"\n🔹 Role Permission Counts:")
    async for role in db.roles.find().sort("priority", -1):
        perm_count = len(role.get("permissions", []))
        print(f"   • {role['display_name']:30} {perm_count:3} permissions")

    print("\n" + "="*70)
    print("✨ MONGODB CLEANUP COMPLETED!")
    print("="*70)


async def main():
    """Main execution function."""
    print("\n")
    print("="*70)
    print("🧹 MONGODB PERMISSION CLEANUP")
    print("="*70)
    print(f"📅 Started at: {datetime.utcnow().isoformat()}")
    print(f"\nℹ️  Will keep only {len(PERMISSIONS_TO_KEEP)} permissions")
    print("   All others will be removed from the database")

    # Connect to MongoDB
    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    try:
        # Step 1: Clean up permissions
        deleted = await cleanup_permissions(db)

        # Step 2: Update role permissions
        await cleanup_role_permissions(db)

        # Step 3: Print summary
        await print_final_summary(db)

        print(f"\n📅 Completed at: {datetime.utcnow().isoformat()}")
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
