#!/usr/bin/env python3
"""
Fix User Permissions - Update Legacy Roles to New RBAC System

This script:
1. Finds users with legacy roles (super_super_admin, supersuperadmin, etc.)
2. Assigns them the new 'superadmin' role with all 402 permissions
3. Clears their permission cache
4. Updates their user_roles assignments
"""

import sys
import os
import asyncio
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from bson import ObjectId

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"

# Legacy role names to fix
LEGACY_ADMIN_ROLES = [
    "super_super_admin",
    "supersuperadmin",
    "super_admin",
    "hq_admin",
    "superadmin"  # Also update existing superadmin to ensure they have latest permissions
]


async def fix_user_permissions(user_email: str = None):
    """Fix permissions for users with legacy admin roles."""
    print("\n" + "="*70)
    print("🔧 FIXING USER PERMISSIONS - LEGACY RBAC TO NEW RBAC")
    print("="*70)
    print(f"📅 Started at: {datetime.utcnow().isoformat()}\n")

    # Connect to MongoDB
    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    try:
        users_collection = db.users
        roles_collection = db.roles
        user_roles_collection = db.user_role_assignments  # Use correct collection name
        permissions_collection = db.permissions
        cache_collection = db.permission_cache

        # Step 1: Ensure superadmin role exists with all permissions
        print("📋 Step 1: Checking superadmin role...")
        all_permissions = await permissions_collection.find({"is_active": True}).to_list(None)
        all_permission_names = [p["name"] for p in all_permissions]
        print(f"   Found {len(all_permission_names)} active permissions")

        superadmin_role = await roles_collection.find_one({"name": "superadmin"})
        if superadmin_role:
            await roles_collection.update_one(
                {"name": "superadmin"},
                {
                    "$set": {
                        "permissions": all_permission_names,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            print(f"   ✅ Updated superadmin role with {len(all_permission_names)} permissions\n")
        else:
            superadmin_doc = {
                "name": "superadmin",
                "display_name": "Super Administrator",
                "description": "Full system access with all permissions across all branches",
                "permissions": all_permission_names,
                "is_system": True,
                "is_active": True,
                "priority": 1000,
                "branch_specific": False,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }
            await roles_collection.insert_one(superadmin_doc)
            print(f"   ✅ Created superadmin role with {len(all_permission_names)} permissions\n")

        # Step 2: Find users to fix
        print("🔍 Step 2: Finding users with legacy admin roles...")

        if user_email:
            # Fix specific user
            users_to_fix = await users_collection.find({"email": user_email}).to_list(None)
            if not users_to_fix:
                print(f"   ❌ User with email '{user_email}' not found")
                return False
        else:
            # Find all users with legacy role assignments
            legacy_assignments = await user_roles_collection.find({
                "role_id": {"$in": LEGACY_ADMIN_ROLES},
                "is_active": True
            }).to_list(None)

            user_ids = list(set([a["user_id"] for a in legacy_assignments]))

            # Also find users with legacy role field
            users_with_role_field = await users_collection.find({
                "role": {"$in": LEGACY_ADMIN_ROLES}
            }).to_list(None)

            for user in users_with_role_field:
                user_id = str(user["_id"])
                if user_id not in user_ids:
                    user_ids.append(user_id)

            # Get full user documents
            users_to_fix = []
            for user_id in user_ids:
                try:
                    user_oid = ObjectId(user_id) if isinstance(user_id, str) else user_id
                    user = await users_collection.find_one({"_id": user_oid})
                    if user:
                        users_to_fix.append(user)
                except:
                    pass

        print(f"   Found {len(users_to_fix)} users to fix\n")

        if not users_to_fix:
            print("   ℹ️  No users need fixing")
            return True

        # Step 3: Fix each user
        print("🔧 Step 3: Fixing user permissions...")
        fixed_count = 0

        for user in users_to_fix:
            user_id = str(user["_id"])
            email = user.get("email", "unknown")

            print(f"\n   Processing user: {email} (ID: {user_id})")

            # 3a. Remove old role assignments
            deleted = await user_roles_collection.delete_many({
                "user_id": user_id,
                "role_id": {"$in": LEGACY_ADMIN_ROLES}
            })
            if deleted.deleted_count > 0:
                print(f"      ❌ Removed {deleted.deleted_count} legacy role assignments")

            # 3b. Create new superadmin role assignment
            existing_superadmin = await user_roles_collection.find_one({
                "user_id": user_id,
                "role_id": "superadmin",
                "is_active": True
            })

            if not existing_superadmin:
                role_assignment = {
                    "user_id": user_id,
                    "role_id": "superadmin",
                    "branch_id": None,
                    "granted_by": user_id,
                    "granted_at": datetime.utcnow(),
                    "expires_at": None,
                    "is_active": True,
                    "context": {
                        "migration": True,
                        "migrated_from": user.get("role", "unknown"),
                        "script": "fix_user_permissions.py"
                    }
                }
                await user_roles_collection.insert_one(role_assignment)
                print(f"      ✅ Assigned superadmin role")
            else:
                print(f"      ℹ️  Already has superadmin role")

            # 3c. Update user document if it has legacy role field
            if "role" in user:
                await users_collection.update_one(
                    {"_id": user["_id"]},
                    {
                        "$set": {
                            "role": "superadmin",
                            "is_superuser": True,
                            "updated_at": datetime.utcnow()
                        }
                    }
                )
                print(f"      ✅ Updated user document role field")

            # 3d. Clear permission cache
            cache_deleted = await cache_collection.delete_many({"user_id": user_id})
            if cache_deleted.deleted_count > 0:
                print(f"      🔄 Cleared {cache_deleted.deleted_count} cache entries")

            fixed_count += 1
            print(f"      ✅ User fixed successfully")

        # Step 4: Summary
        print("\n" + "="*70)
        print("📊 SUMMARY")
        print("="*70)
        print(f"   ✅ Fixed {fixed_count} users")
        print(f"   📦 All users now have superadmin role with {len(all_permission_names)} permissions")
        print(f"   🔄 Permission caches cleared - will rebuild on next login")
        print("="*70)

        print(f"\n📅 Completed at: {datetime.utcnow().isoformat()}")
        return True

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        client.close()


async def main():
    """Main execution function."""
    import argparse

    parser = argparse.ArgumentParser(description="Fix user permissions for legacy admin roles")
    parser.add_argument("--email", help="Fix specific user by email (optional)")
    args = parser.parse_args()

    success = await fix_user_permissions(user_email=args.email)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())
