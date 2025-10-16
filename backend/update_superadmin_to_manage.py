#!/usr/bin/env python3
"""
Update superadmin role to use only .manage permissions instead of individual permissions
This makes the role cleaner and easier to maintain
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
import os
from datetime import datetime

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"

async def update_superadmin_role():
    """Update superadmin role to use only .manage permissions"""

    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    roles_collection = db.roles
    permissions_collection = db.permissions
    cache_collection = db.permission_cache

    print("🔄 Updating superadmin role to use .manage permissions only\n")

    # Get the superadmin role
    superadmin = await roles_collection.find_one({"name": "superadmin"})

    if not superadmin:
        print("❌ Superadmin role not found!")
        client.close()
        return

    # Get current permissions
    current_perms = superadmin.get('permissions', [])
    print(f"Current permissions: {len(current_perms)}")

    # Get all .manage permissions from the database
    manage_permissions = []
    cursor = permissions_collection.find({
        "name": {"$regex": r"\.manage$"},
        "is_active": True
    })

    async for perm in cursor:
        manage_permissions.append(perm['name'])

    print(f"Found {len(manage_permissions)} .manage permissions in database")
    print(f"\nSample .manage permissions:")
    for perm in sorted(manage_permissions)[:10]:
        print(f"  • {perm}")

    # Also add critical system permissions that don't follow .manage pattern
    critical_permissions = [
        "system.full_access",
        "system.manage_permissions",
        "system.manage_roles",
        "system.manage_users",
        "system.view_logs",
        "system.manage_settings",
        "branch.view_all",
        "branch.manage_all"
    ]

    # Filter critical permissions to only those that exist
    existing_critical = []
    for perm in critical_permissions:
        exists = await permissions_collection.find_one({"name": perm})
        if exists:
            existing_critical.append(perm)

    print(f"\nCritical system permissions to include: {len(existing_critical)}")
    for perm in existing_critical:
        print(f"  • {perm}")

    # Combine .manage permissions with critical permissions
    new_permissions = sorted(set(manage_permissions + existing_critical))

    print(f"\n📊 Summary:")
    print(f"  Before: {len(current_perms)} individual permissions")
    print(f"  After:  {len(new_permissions)} permissions (mostly .manage)")
    print(f"  Reduction: {len(current_perms) - len(new_permissions)} permissions")
    print(f"  After expansion: ~{len(new_permissions) * 14} effective permissions")

    # Update the role
    result = await roles_collection.update_one(
        {"name": "superadmin"},
        {
            "$set": {
                "permissions": new_permissions,
                "updated_at": datetime.utcnow(),
                "description": "Super Administrator with full system access via .manage permissions"
            }
        }
    )

    if result.modified_count > 0:
        print(f"\n✅ Superadmin role updated successfully!")
    else:
        print(f"\n⚠️  No changes made (role might already be up to date)")

    # Clear all permission caches to ensure changes take effect
    print(f"\n🔄 Clearing permission cache...")
    deleted = await cache_collection.delete_many({})
    print(f"   Cleared {deleted.deleted_count} cache entries")

    # Verify the update
    print(f"\n🔍 Verifying update...")
    updated_role = await roles_collection.find_one({"name": "superadmin"})
    updated_perms = updated_role.get('permissions', [])

    print(f"   Updated role has {len(updated_perms)} permissions")

    # Count .manage permissions
    manage_count = sum(1 for p in updated_perms if '.manage' in p)
    print(f"   {manage_count} are .manage permissions")
    print(f"   {len(updated_perms) - manage_count} are other critical permissions")

    # Show breakdown by category
    print(f"\n📋 Permission breakdown:")
    categories = {}
    for perm in updated_perms:
        resource = perm.split('.')[0]
        if resource not in categories:
            categories[resource] = []
        categories[resource].append(perm)

    # Show top 10 categories
    sorted_categories = sorted(categories.items(), key=lambda x: len(x[1]), reverse=True)
    for resource, perms in sorted_categories[:10]:
        print(f"   {resource}: {len(perms)} permission(s)")
        for p in perms[:3]:
            print(f"      • {p}")
        if len(perms) > 3:
            print(f"      ... and {len(perms) - 3} more")

    print(f"\n{'='*60}")
    print(f"✅ Update complete!")
    print(f"{'='*60}")
    print(f"\n💡 Next steps:")
    print(f"   1. Users need to log out and log back in to get new permissions")
    print(f"   2. Or wait for cache to expire (1 hour)")
    print(f"   3. Test with: python3 test_manage_crud_access.py")

    client.close()

if __name__ == "__main__":
    asyncio.run(update_superadmin_role())
