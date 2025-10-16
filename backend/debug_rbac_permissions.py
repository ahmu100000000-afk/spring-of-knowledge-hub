#!/usr/bin/env python3
"""
Debug script to understand why /auth/me returns empty permissions
"""

import asyncio
import sys
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
from datetime import datetime

# MongoDB connection
MONGODB_URL = "mongodb://localhost:27017"
DATABASE_NAME = "school_management"


async def debug_rbac_system():
    """Debug the RBAC system to find why permissions are empty"""
    print("\n" + "="*80)
    print("🔍 RBAC System Debug - Finding Empty Permissions Issue")
    print("="*80)

    client = AsyncIOMotorClient(MONGODB_URL)
    db = client[DATABASE_NAME]

    try:
        # Test user ID from the error log
        test_user_id = "68e62acb5e3b493c50a9079b"

        print(f"\n📋 Debugging for user_id: {test_user_id}")
        print("-" * 80)

        # Step 1: Check if user exists
        print("\n1️⃣  Checking user document...")
        user = await db.users.find_one({"_id": ObjectId(test_user_id)})

        if not user:
            print(f"   ❌ User not found with ID: {test_user_id}")
            return False

        print(f"   ✅ User found:")
        print(f"      - Email: {user.get('email')}")
        print(f"      - Role: {user.get('role')}")
        print(f"      - Branch ID: {user.get('branch_id')}")
        print(f"      - Full Name: {user.get('full_name')}")

        user_role = user.get('role')

        # Step 2: Check user_role_assignments collection
        print("\n2️⃣  Checking user_role_assignments collection...")

        # Check if collection exists
        collections = await db.list_collection_names()
        if 'user_role_assignments' not in collections:
            print("   ⚠️  WARNING: 'user_role_assignments' collection DOES NOT EXIST!")
            print("   This is likely why permissions are empty.")
        else:
            print("   ✅ Collection exists")

            # Check for role assignments
            role_assignments = []
            async for assignment in db.user_role_assignments.find({"user_id": test_user_id}):
                role_assignments.append(assignment)

            async for assignment in db.user_role_assignments.find({"user_id": ObjectId(test_user_id)}):
                role_assignments.append(assignment)

            print(f"   Found {len(role_assignments)} role assignments")

            if role_assignments:
                for assignment in role_assignments:
                    print(f"      - Role ID: {assignment.get('role_id')}")
                    print(f"      - Branch ID: {assignment.get('branch_id')}")
                    print(f"      - Is Active: {assignment.get('is_active')}")
            else:
                print("   ⚠️  WARNING: No role assignments found for this user!")
                print("   The user has role='{}' in users collection but no entries in user_role_assignments".format(user_role))

        # Step 3: Check roles collection
        print("\n3️⃣  Checking roles collection...")

        if user_role:
            role_doc = await db.roles.find_one({"name": user_role, "is_active": True})

            if not role_doc:
                print(f"   ❌ Role '{user_role}' not found in roles collection!")
            else:
                print(f"   ✅ Role found:")
                print(f"      - Name: {role_doc.get('name')}")
                print(f"      - Display Name: {role_doc.get('display_name')}")
                print(f"      - Is Active: {role_doc.get('is_active')}")
                print(f"      - Permissions: {len(role_doc.get('permissions', []))} permissions")

                # Show sample permissions
                perms = role_doc.get('permissions', [])
                if perms:
                    print(f"      - Sample permissions (first 5):")
                    for perm in perms[:5]:
                        # Check if it's ObjectId or string
                        if isinstance(perm, ObjectId):
                            print(f"         • {perm} (ObjectId)")
                        else:
                            print(f"         • {perm} (string)")
                else:
                    print(f"      ⚠️  WARNING: Role has EMPTY permissions array!")

        # Step 4: Check permissions collection
        print("\n4️⃣  Checking permissions collection...")

        total_permissions = await db.permissions.count_documents({"is_active": True})
        print(f"   Total active permissions in database: {total_permissions}")

        # Step 5: Simulate get_user_permissions call
        print("\n5️⃣  Simulating get_user_permissions() flow...")

        from app.services.rbac_service import RBACService

        rbac_service = RBACService(db)

        try:
            permissions_response = await rbac_service.get_user_permissions(
                user_id=test_user_id,
                branch_id=user.get('branch_id'),
                use_cache=False  # Don't use cache for debugging
            )

            print(f"   ✅ get_user_permissions() returned successfully:")
            print(f"      - Roles: {len(permissions_response.roles)} roles")
            print(f"      - Permissions: {len(permissions_response.permissions)} permissions")
            print(f"      - Cached: {permissions_response.cached}")

            if permissions_response.roles:
                print(f"      - Role details:")
                for role in permissions_response.roles:
                    print(f"         • {role}")
            else:
                print(f"      ⚠️  WARNING: No roles returned!")

            if permissions_response.permissions:
                print(f"      - Sample permissions (first 10):")
                for perm in permissions_response.permissions[:10]:
                    print(f"         • {perm}")
            else:
                print(f"      ⚠️  WARNING: No permissions returned!")

        except Exception as e:
            print(f"   ❌ ERROR calling get_user_permissions(): {e}")
            import traceback
            traceback.print_exc()

        # Step 6: Diagnosis and recommendations
        print("\n" + "="*80)
        print("📊 DIAGNOSIS")
        print("="*80)

        if 'user_role_assignments' not in collections:
            print("\n❌ PROBLEM IDENTIFIED:")
            print("   The 'user_role_assignments' collection does not exist!")
            print("")
            print("   The system expects role assignments to be in this collection,")
            print("   but users only have 'role' field in their user document.")
            print("")
            print("💡 SOLUTION:")
            print("   We need to either:")
            print("   1. Migrate user roles from users.role to user_role_assignments collection")
            print("   2. OR modify RBACService to fall back to users.role when no assignments exist")
            return False
        elif len(role_assignments) == 0:
            print("\n❌ PROBLEM IDENTIFIED:")
            print("   User has no role assignments in 'user_role_assignments' collection!")
            print(f"   User has role='{user_role}' in users document, but no assignments.")
            print("")
            print("💡 SOLUTION:")
            print("   Create role assignment entries for users based on their users.role field")
            return False
        else:
            print("\n✅ Role assignments exist, investigating further...")
            return True

    finally:
        client.close()


async def check_all_users():
    """Check how many users have role assignments"""
    print("\n" + "="*80)
    print("📊 Checking all users for role assignments")
    print("="*80)

    client = AsyncIOMotorClient(MONGODB_URL)
    db = client[DATABASE_NAME]

    try:
        # Check if collection exists
        collections = await db.list_collection_names()

        total_users = await db.users.count_documents({})
        print(f"\n   Total users in database: {total_users}")

        if 'user_role_assignments' in collections:
            total_assignments = await db.user_role_assignments.count_documents({})
            print(f"   Total role assignments: {total_assignments}")
        else:
            print(f"   ⚠️  user_role_assignments collection does not exist!")
            print(f"   This means ALL users will have empty permissions!")

        # Sample users
        print(f"\n   Sample users (first 3):")
        count = 0
        async for user in db.users.find().limit(3):
            count += 1
            user_id = str(user['_id'])
            print(f"\n   User {count}:")
            print(f"      - ID: {user_id}")
            print(f"      - Email: {user.get('email')}")
            print(f"      - Role (in users): {user.get('role')}")

            if 'user_role_assignments' in collections:
                # Check for assignments
                assignment = await db.user_role_assignments.find_one({
                    "$or": [
                        {"user_id": user_id},
                        {"user_id": user['_id']}
                    ]
                })

                if assignment:
                    print(f"      - Has role assignment: ✅")
                else:
                    print(f"      - Has role assignment: ❌")

    finally:
        client.close()


async def main():
    """Run all diagnostic checks"""
    print("\n")
    print("="*80)
    print("🚀 RBAC PERMISSIONS DEBUG - Empty Permissions Issue")
    print("="*80)

    try:
        # Check specific user
        await debug_rbac_system()

        # Check all users
        await check_all_users()

        print("\n" + "="*80)
        print("✅ Debug complete!")
        print("="*80)

        return True

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
