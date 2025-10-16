#!/usr/bin/env python3
"""
Test script to reproduce the 500 error on /users/ endpoint
"""
import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.db import get_db
from app.services.rbac_service import RBACService
from app.utils.auth import create_access_token
from app.utils.dynamic_rbac import get_current_user_permissions

async def test_users_endpoint_error():
    """Test what happens when we try to get user permissions"""
    print("🔍 Testing RBAC service that might be causing the 500 error...")

    try:
        # Get database connection
        db = get_db()
        print("✅ Database connection successful")

        # Initialize RBAC service
        rbac_service = RBACService(db)
        print("✅ RBAC service initialized")

        # Try to get permissions for a superadmin user
        user_id = "68dc0e177ca20f5710c7ec83"  # superadmin user
        print(f"🔍 Getting permissions for user: {user_id}")

        permissions_response = await rbac_service.get_user_permissions(
            user_id=user_id,
            branch_id=None,
            use_cache=True
        )

        print(f"✅ User permissions retrieved successfully:")
        print(f"   - Roles: {[r['name'] for r in permissions_response.roles]}")
        print(f"   - Permissions count: {len(permissions_response.permissions)}")
        print(f"   - Cached: {permissions_response.cached}")

        # Now test the dynamic RBAC get_current_user_permissions function
        print("\n🔍 Testing get_current_user_permissions function...")

        # Create a mock token payload
        token_payload = {
            "sub": user_id,
            "email": "superadmin@springofknowledge.edu",
            "role": "superadmin",
            "branch_id": None,
            "full_name": "Super Administrator"
        }

        # Mock request object
        class MockRequest:
            def __init__(self):
                self.state = type('State', (), {})()

        request = MockRequest()

        user_with_permissions = await get_current_user_permissions(request, token_payload, db)

        print(f"✅ get_current_user_permissions successful:")
        print(f"   - User ID: {user_with_permissions.get('user_id')}")
        print(f"   - Roles: {[r.get('name') for r in user_with_permissions.get('roles', [])]}")
        print(f"   - Permissions count: {len(user_with_permissions.get('permissions', []))}")

        print("\n🎉 All tests passed! The RBAC system is working correctly.")
        print("The 500 error might be happening somewhere else in the users endpoint.")

    except Exception as e:
        print(f"❌ ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

    return True

if __name__ == "__main__":
    result = asyncio.run(test_users_endpoint_error())
    sys.exit(0 if result else 1)