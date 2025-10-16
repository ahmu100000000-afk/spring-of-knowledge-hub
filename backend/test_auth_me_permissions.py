#!/usr/bin/env python3
"""
Test script to verify /auth/me returns permissions
"""

import asyncio
import sys
from app.routers.auth import get_current_user_info
from app.utils.dynamic_rbac import get_current_user_permissions
from unittest.mock import AsyncMock, MagicMock


async def test_auth_me_returns_permissions():
    """Test that /auth/me endpoint returns permissions array"""
    print("\n" + "="*80)
    print("🧪 Testing /auth/me Endpoint - Permissions Return")
    print("="*80)

    # Mock current user with permissions
    mock_user = {
        "user_id": "test-user-123",
        "sub": "test-user-123",
        "email": "admin@example.com",
        "full_name": "Test Admin",
        "role": "hq_admin",
        "branch_id": "branch-123",
        "permissions": [
            "student.create",
            "student.read",
            "student.update",
            "student.delete",
            "student.manage",
            "teacher.create",
            "teacher.read",
            "class.read",
            "payment.manage",
            # ... more permissions
        ]
    }

    # Call the endpoint function directly
    result = await get_current_user_info(current_user=mock_user)

    print(f"\n✅ Endpoint Response:")
    print(f"   user_id: {result.get('user_id')}")
    print(f"   email: {result.get('email')}")
    print(f"   role: {result.get('role')}")
    print(f"   branch_id: {result.get('branch_id')}")
    print(f"   permissions: {type(result.get('permissions'))}")
    print(f"   permissions count: {len(result.get('permissions', []))}")

    # Verify permissions are included
    assert 'permissions' in result, "❌ FAILED: 'permissions' key not in response"
    assert isinstance(result['permissions'], list), "❌ FAILED: 'permissions' is not a list"
    assert len(result['permissions']) > 0, "❌ FAILED: 'permissions' array is empty"

    print(f"\n✅ SUCCESS: /auth/me endpoint returns permissions!")
    print(f"   ✓ 'permissions' key present in response")
    print(f"   ✓ permissions is a list")
    print(f"   ✓ permissions array has {len(result['permissions'])} items")

    # Show sample permissions
    print(f"\n📋 Sample Permissions:")
    for perm in result['permissions'][:10]:
        print(f"   - {perm}")
    if len(result['permissions']) > 10:
        print(f"   ... and {len(result['permissions']) - 10} more")

    return True


async def main():
    """Run all tests"""
    print("\n")
    print("="*80)
    print("🚀 RBAC FIX VERIFICATION - /auth/me Permissions Test")
    print("="*80)

    try:
        success = await test_auth_me_returns_permissions()

        print("\n" + "="*80)
        if success:
            print("✅ ALL TESTS PASSED!")
            print("="*80)
            print("\n✨ The /auth/me endpoint is correctly configured to return permissions!")
            print("\nNext Steps:")
            print("  1. Deploy these changes to the server")
            print("  2. Frontend will automatically use /auth/me to get permissions")
            print("  3. No more 520 errors from batch permission checking")
            print("  4. Fast local permission checks in frontend")
            return True
        else:
            print("❌ SOME TESTS FAILED")
            print("="*80)
            return False

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
