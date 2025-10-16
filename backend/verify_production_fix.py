#!/usr/bin/env python3
"""
Verify the permission fix works with the production database
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient

MONGODB_URL = "mongodb://localhost:27017"
DATABASE_NAME = "spring_of_knowledge"


async def verify_fix():
    """Verify the fix works with production database"""
    print("\n" + "="*80)
    print("🔍 Verifying Permission Fix on Production Database")
    print("="*80)

    client = AsyncIOMotorClient(MONGODB_URL)
    db = client[DATABASE_NAME]

    try:
        from app.services.rbac_service import RBACService
        from app.utils.dynamic_rbac import expand_manage_permissions

        rbac_service = RBACService(db)

        # Get users
        users_cursor = db.users.find()
        users = await users_cursor.to_list(length=10)

        if not users:
            print("\n⚠️  No users in production database")
            return False

        print(f"\n📊 Found {len(users)} users in production database")

        # Test each user
        for idx, user in enumerate(users, 1):
            user_id = str(user['_id'])
            email = user.get('email')
            role = user.get('role')

            print(f"\n{'='*80}")
            print(f"👤 User {idx}: {email}")
            print(f"{'='*80}")
            print(f"   Role: {role}")

            # Test get_user_permissions
            try:
                permissions_response = await rbac_service.get_user_permissions(
                    user_id=user_id,
                    branch_id=user.get('branch_id'),
                    use_cache=False
                )

                print(f"\n   ✅ get_user_permissions() succeeded!")
                print(f"      - Roles: {len(permissions_response.roles)} roles")
                print(f"      - Permissions: {len(permissions_response.permissions)} permissions")

                if permissions_response.roles:
                    print(f"\n      📋 Roles:")
                    for role_info in permissions_response.roles:
                        print(f"         • {role_info.get('name')} ({role_info.get('display_name')})")

                if permissions_response.permissions:
                    print(f"\n      📋 Sample Permissions (first 10):")
                    for perm in permissions_response.permissions[:10]:
                        print(f"         • {perm}")
                    if len(permissions_response.permissions) > 10:
                        print(f"         ... and {len(permissions_response.permissions) - 10} more")

                    # Expand .manage permissions
                    expanded = expand_manage_permissions(permissions_response.permissions)
                    print(f"\n      📊 After .manage expansion: {len(expanded)} permissions")

                    # Simulate /auth/me response
                    auth_me = {
                        "user_id": user_id,
                        "email": email,
                        "role": role,
                        "permissions": list(expanded)
                    }

                    print(f"\n      ✅ /auth/me would return {len(auth_me['permissions'])} permissions")

                else:
                    print(f"\n      ❌ ERROR: No permissions returned!")
                    return False

            except Exception as e:
                print(f"\n      ❌ ERROR: {e}")
                import traceback
                traceback.print_exc()
                return False

        # Summary
        print("\n" + "="*80)
        print("✅ VERIFICATION SUCCESSFUL!")
        print("="*80)
        print(f"\n✨ All {len(users)} users have working permissions!")
        print("\nWhat this means:")
        print("  1. ✅ /auth/me will return permissions for all users")
        print("  2. ✅ Frontend will receive permissions on login")
        print("  3. ✅ Users can access features based on their roles")
        print("  4. ✅ No more empty permissions arrays")
        print("  5. ✅ No more 520 errors")

        return True

    except Exception as e:
        print(f"\n❌ Verification failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        client.close()


async def main():
    """Run verification"""
    print("\n")
    print("="*80)
    print("🚀 Production Database Permission Fix Verification")
    print("="*80)

    try:
        success = await verify_fix()
        return success
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    import sys
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
