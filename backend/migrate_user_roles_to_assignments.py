#!/usr/bin/env python3
"""
Migration script to populate user_role_assignments collection from users.role field

This fixes the empty permissions issue by creating role assignment entries
for all existing users based on their 'role' field in the users collection.
"""

import asyncio
import sys
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
from datetime import datetime

# MongoDB connection
MONGODB_URL = "mongodb://localhost:27017"
DATABASE_NAME = "school_management"


async def migrate_user_roles():
    """Migrate user roles from users.role to user_role_assignments collection"""
    print("\n" + "="*80)
    print("🔄 Migrating User Roles to user_role_assignments Collection")
    print("="*80)

    client = AsyncIOMotorClient(MONGODB_URL)
    db = client[DATABASE_NAME]

    try:
        # Count existing users
        total_users = await db.users.count_documents({})
        print(f"\n📊 Total users in database: {total_users}")

        if total_users == 0:
            print("\n⚠️  No users found in database. This is expected if:")
            print("   1. This is a fresh installation")
            print("   2. Users haven't been created yet")
            print("")
            print("   The system will automatically create role assignments when users log in.")
            print("   No migration needed at this time.")
            return True

        # Get all unique roles from users
        pipeline = [
            {"$group": {"_id": "$role"}},
            {"$sort": {"_id": 1}}
        ]

        unique_roles = []
        async for doc in db.users.aggregate(pipeline):
            if doc['_id']:  # Skip null roles
                unique_roles.append(doc['_id'])

        print(f"\n📋 Found {len(unique_roles)} unique roles in users collection:")
        for role in unique_roles:
            count = await db.users.count_documents({"role": role})
            print(f"   - {role}: {count} users")

        # Check which roles exist in roles collection
        print(f"\n🔍 Checking roles collection...")
        missing_roles = []

        for role_name in unique_roles:
            role_doc = await db.roles.find_one({"name": role_name, "is_active": True})
            if not role_doc:
                missing_roles.append(role_name)
                print(f"   ❌ Role '{role_name}' not found in roles collection!")
            else:
                perms_count = len(role_doc.get('permissions', []))
                print(f"   ✅ Role '{role_name}' found ({perms_count} permissions)")

        if missing_roles:
            print(f"\n⚠️  WARNING: {len(missing_roles)} roles are missing from roles collection:")
            for role in missing_roles:
                print(f"   - {role}")
            print("")
            print("   These roles need to be created before migration can proceed.")
            print("   Run: python3 populate_complete_rbac.py")
            return False

        # Create user_role_assignments
        print(f"\n🔄 Creating role assignments...")

        created_count = 0
        skipped_count = 0
        error_count = 0

        async for user in db.users.find():
            user_id = str(user['_id'])
            user_role = user.get('role')

            if not user_role:
                print(f"   ⚠️  Skipping user {user.get('email')} - no role assigned")
                skipped_count += 1
                continue

            # Get role document
            role_doc = await db.roles.find_one({"name": user_role, "is_active": True})
            if not role_doc:
                print(f"   ❌ Skipping user {user.get('email')} - role '{user_role}' not found")
                error_count += 1
                continue

            role_id = str(role_doc['_id'])

            # Check if assignment already exists
            existing = await db.user_role_assignments.find_one({
                "$or": [
                    {"user_id": user_id, "role_id": role_id},
                    {"user_id": user['_id'], "role_id": role_id}
                ],
                "is_active": True
            })

            if existing:
                skipped_count += 1
                continue

            # Create role assignment
            assignment = {
                "user_id": user_id,  # Store as string for consistency
                "role_id": role_id,
                "branch_id": user.get('branch_id'),
                "granted_by": "system_migration",
                "granted_at": user.get('created_at') or datetime.utcnow(),
                "is_active": True,
                "context": {
                    "migration": True,
                    "migrated_at": datetime.utcnow().isoformat(),
                    "source": "users.role"
                }
            }

            try:
                await db.user_role_assignments.insert_one(assignment)
                created_count += 1
                print(f"   ✅ Created assignment for {user.get('email')} → {user_role}")
            except Exception as e:
                print(f"   ❌ Error creating assignment for {user.get('email')}: {e}")
                error_count += 1

        # Summary
        print("\n" + "="*80)
        print("📊 MIGRATION SUMMARY")
        print("="*80)
        print(f"   Total users: {total_users}")
        print(f"   ✅ Created: {created_count}")
        print(f"   ⏭️  Skipped (already exists): {skipped_count}")
        print(f"   ❌ Errors: {error_count}")

        if created_count > 0:
            print("\n✅ Migration successful!")
            print("   User role assignments have been created.")
            print("   Users will now have permissions based on their roles.")
        elif skipped_count == total_users:
            print("\n✅ All users already have role assignments - nothing to migrate.")
        else:
            print("\n⚠️  Migration completed with some issues.")
            print("   Check the errors above and fix any missing roles.")

        # Verify by testing a user
        if created_count > 0:
            print("\n🧪 Verifying migration...")
            test_user = await db.users.find_one()
            if test_user:
                test_user_id = str(test_user['_id'])
                assignment = await db.user_role_assignments.find_one({"user_id": test_user_id})

                if assignment:
                    print(f"   ✅ Verification passed - user {test_user.get('email')} has role assignment")
                else:
                    print(f"   ❌ Verification failed - couldn't find assignment for test user")

        return created_count > 0 or skipped_count == total_users

    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        client.close()


async def main():
    """Run migration"""
    print("\n")
    print("="*80)
    print("🚀 User Role Migration - users.role → user_role_assignments")
    print("="*80)

    try:
        success = await migrate_user_roles()

        print("\n" + "="*80)
        if success:
            print("✅ MIGRATION COMPLETE!")
            print("="*80)
            print("\nNext steps:")
            print("  1. Restart the FastAPI server")
            print("  2. Test /auth/me endpoint - should now return permissions")
            print("  3. Verify frontend receives permissions array")
        else:
            print("❌ MIGRATION FAILED")
            print("="*80)
            print("\nFix the issues above and try again.")

        return success

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
