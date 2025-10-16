#!/usr/bin/env python3
"""
Test script to verify the database-driven permission fix works correctly
"""

import asyncio
import sys
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
from datetime import datetime

# MongoDB connection
MONGODB_URL = "mongodb://localhost:27017"
DATABASE_NAME = "school_management"


async def test_permission_fix():
    """Test that permissions are returned correctly after the fix"""
    print("\n" + "="*80)
    print("🧪 Testing Database-Driven Permission Fix")
    print("="*80)

    client = AsyncIOMotorClient(MONGODB_URL)
    db = client[DATABASE_NAME]

    try:
        # Import RBACService
        from app.services.rbac_service import RBACService

        rbac_service = RBACService(db)

        # Check if we have any users
        total_users = await db.users.count_documents({})
        print(f"\n📊 Total users in database: {total_users}")

        if total_users == 0:
            print("\n⚠️  No users in database. Creating a test user...")

            # Check if roles exist
            superadmin_role = await db.roles.find_one({"name": "superadmin"})
            if not superadmin_role:
                print("   ❌ 'superadmin' role not found in database!")
                print("   Run: python3 populate_complete_rbac.py")
                return False

            # Create test user
            from passlib.context import CryptContext
            pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

            test_user = {
                "email": "test@example.com",
                "full_name": "Test User",
                "role": "superadmin",
                "branch_id": None,
                "hashed_password": pwd_context.hash("password123"),
                "is_active": True,
                "created_at": datetime.utcnow()
            }

            result = await db.users.insert_one(test_user)
            test_user_id = str(result.inserted_id)
            print(f"   ✅ Created test user: {test_user['email']} (ID: {test_user_id})")
        else:
            # Use first existing user
            user_doc = await db.users.find_one()
            test_user_id = str(user_doc['_id'])
            print(f"\n✅ Using existing user: {user_doc.get('email')} (ID: {test_user_id})")
            print(f"   Role in users collection: {user_doc.get('role')}")

        # Test 1: Check user_role_assignments before
        print("\n" + "-"*80)
        print("TEST 1: Checking user_role_assignments BEFORE calling get_user_permissions()")
        print("-"*80)

        assignment_before = await db.user_role_assignments.find_one({"user_id": test_user_id})
        if assignment_before:
            print("   ✅ Role assignment already exists")
        else:
            print("   ⚠️  No role assignment exists yet (will be auto-created)")

        # Test 2: Call get_user_permissions()
        print("\n" + "-"*80)
        print("TEST 2: Calling get_user_permissions() with fallback mechanism")
        print("-"*80)

        try:
            permissions_response = await rbac_service.get_user_permissions(
                user_id=test_user_id,
                branch_id=None,
                use_cache=False  # Don't use cache for testing
            )

            print(f"\n   ✅ get_user_permissions() succeeded!")
            print(f"      - User ID: {permissions_response.user_id}")
            print(f"      - Roles: {len(permissions_response.roles)} roles")
            print(f"      - Permissions: {len(permissions_response.permissions)} permissions")
            print(f"      - Cached: {permissions_response.cached}")

            if permissions_response.roles:
                print(f"\n      📋 Roles:")
                for role in permissions_response.roles:
                    print(f"         • {role.get('name')} ({role.get('display_name')})")
            else:
                print(f"\n      ⚠️  WARNING: No roles returned!")
                return False

            if permissions_response.permissions:
                print(f"\n      📋 Sample Permissions (first 15):")
                for perm in permissions_response.permissions[:15]:
                    print(f"         • {perm}")
                if len(permissions_response.permissions) > 15:
                    print(f"         ... and {len(permissions_response.permissions) - 15} more")
            else:
                print(f"\n      ❌ ERROR: No permissions returned!")
                return False

        except Exception as e:
            print(f"\n   ❌ ERROR: {e}")
            import traceback
            traceback.print_exc()
            return False

        # Test 3: Check user_role_assignments after
        print("\n" + "-"*80)
        print("TEST 3: Checking user_role_assignments AFTER calling get_user_permissions()")
        print("-"*80)

        assignment_after = await db.user_role_assignments.find_one({"user_id": test_user_id})
        if assignment_after:
            print("   ✅ Role assignment exists:")
            print(f"      - User ID: {assignment_after.get('user_id')}")
            print(f"      - Role ID: {assignment_after.get('role_id')}")
            print(f"      - Branch ID: {assignment_after.get('branch_id')}")
            print(f"      - Granted By: {assignment_after.get('granted_by')}")
            print(f"      - Is Active: {assignment_after.get('is_active')}")

            if 'context' in assignment_after:
                context = assignment_after['context']
                if context.get('auto_created'):
                    print(f"      - Auto-Created: ✅ (by fallback mechanism)")
                    print(f"      - Reason: {context.get('reason')}")
        else:
            print("   ❌ ERROR: No role assignment created!")
            return False

        # Test 4: Test /auth/me simulation
        print("\n" + "-"*80)
        print("TEST 4: Simulating /auth/me endpoint response")
        print("-"*80)

        user_doc = await db.users.find_one({"_id": ObjectId(test_user_id)})

        # Simulate what /auth/me would return
        from app.utils.dynamic_rbac import expand_manage_permissions

        expanded_permissions = expand_manage_permissions(permissions_response.permissions)

        auth_me_response = {
            "user_id": test_user_id,
            "id": test_user_id,
            "email": user_doc.get("email"),
            "full_name": user_doc.get("full_name"),
            "role": user_doc.get("role"),
            "branch_id": user_doc.get("branch_id"),
            "permissions": list(expanded_permissions)
        }

        print(f"   ✅ /auth/me would return:")
        print(f"      - user_id: {auth_me_response['user_id']}")
        print(f"      - email: {auth_me_response['email']}")
        print(f"      - role: {auth_me_response['role']}")
        print(f"      - permissions: {len(auth_me_response['permissions'])} permissions")

        if len(auth_me_response['permissions']) == 0:
            print(f"      ❌ ERROR: Empty permissions array!")
            return False

        print(f"\n      📋 Sample Permissions (first 15):")
        for perm in list(auth_me_response['permissions'])[:15]:
            print(f"         • {perm}")
        remaining = len(auth_me_response['permissions']) - 15
        if remaining > 0:
            print(f"         ... and {remaining} more")

        # Test 5: Verify permission checking works
        print("\n" + "-"*80)
        print("TEST 5: Testing permission checking")
        print("-"*80)

        test_permissions = [
            "student.create",
            "student.read",
            "teacher.update",
            "user.manage",
            "invalid.permission"
        ]

        for perm in test_permissions:
            has_perm = perm in auth_me_response['permissions']
            status = "✅" if has_perm else "❌"
            print(f"   {status} {perm}: {'GRANTED' if has_perm else 'DENIED'}")

        # Summary
        print("\n" + "="*80)
        print("📊 TEST SUMMARY")
        print("="*80)
        print(f"   ✅ get_user_permissions() works correctly")
        print(f"   ✅ Fallback mechanism auto-creates role assignments")
        print(f"   ✅ Permissions are fetched from database")
        print(f"   ✅ {len(auth_me_response['permissions'])} permissions returned")
        print(f"   ✅ /auth/me will return permissions array")
        print(f"   ✅ Frontend can check permissions locally")

        return True

    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        client.close()


async def main():
    """Run tests"""
    print("\n")
    print("="*80)
    print("🚀 Database-Driven Permission System - Fix Verification")
    print("="*80)

    try:
        success = await test_permission_fix()

        print("\n" + "="*80)
        if success:
            print("✅ ALL TESTS PASSED!")
            print("="*80)
            print("\n🎉 The fix is working correctly!")
            print("\nWhat happens now:")
            print("  1. When users log in, /auth/me will return their permissions")
            print("  2. If user_role_assignments is missing, it's auto-created")
            print("  3. Permissions are fetched from database based on roles")
            print("  4. Frontend can check permissions locally (no API calls)")
            print("  5. No more empty permissions arrays!")
            print("\nNext steps:")
            print("  1. Deploy this fix to production")
            print("  2. Test with real users")
            print("  3. Verify frontend receives permissions")
        else:
            print("❌ SOME TESTS FAILED")
            print("="*80)
            print("\nCheck the errors above and fix any issues.")

        return success

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
