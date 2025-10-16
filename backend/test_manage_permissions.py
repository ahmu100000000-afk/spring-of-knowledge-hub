#!/usr/bin/env python3
"""Test script to verify .manage permission expansion"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
import os

load_dotenv()

# Import the expand function
import sys
sys.path.insert(0, os.path.dirname(__file__))
from app.utils.dynamic_rbac import expand_manage_permissions

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"

async def test_manage_expansion():
    """Test that .manage permissions expand to include all CRUD operations"""

    print("🧪 Testing .manage permission expansion\n")

    # Test cases
    test_cases = [
        {
            "input": ["student.manage"],
            "should_include": [
                "student.create",
                "student.read",
                "student.update",
                "student.delete",
                "student.export",
                "student.import",
                "student.view_all",
                "student.view_own",
                "student.view_branch",
                "student.manage"
            ]
        },
        {
            "input": ["payment.manage", "payment.read"],
            "should_include": [
                "payment.create",
                "payment.read",
                "payment.update",
                "payment.delete",
                "payment.manage"
            ]
        },
        {
            "input": ["teacher.read", "student.manage"],
            "should_include": [
                "teacher.read",
                "student.create",
                "student.read",
                "student.update",
                "student.delete"
            ]
        }
    ]

    all_passed = True

    for i, test in enumerate(test_cases, 1):
        print(f"Test {i}: Input permissions: {test['input']}")

        expanded = expand_manage_permissions(test['input'])

        print(f"   Expanded to {len(expanded)} permissions")

        missing = []
        for expected in test['should_include']:
            if expected not in expanded:
                missing.append(expected)

        if missing:
            print(f"   ❌ FAILED - Missing permissions: {missing}")
            all_passed = False
        else:
            print(f"   ✅ PASSED - All expected permissions present")

        print(f"   Sample expanded permissions: {list(expanded)[:10]}")
        print()

    # Now test with actual database
    print("🔍 Testing with actual user permissions from database\n")

    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    # Find a user with superadmin role
    user = await db.users.find_one({"role": "superadmin"})

    if user:
        user_id = str(user["_id"])
        print(f"Testing with user: {user.get('email')}")

        # Get their role assignments
        assignments = await db.user_role_assignments.find({"user_id": user_id}).to_list(None)
        print(f"User has {len(assignments)} role assignment(s)")

        for assignment in assignments:
            role_name = assignment.get("role_id")
            role = await db.roles.find_one({"name": role_name})

            if role:
                print(f"\nRole: {role.get('display_name')} ({role_name})")
                permissions = role.get('permissions', [])
                print(f"Original permissions: {len(permissions)}")

                # Expand
                expanded = expand_manage_permissions(permissions)
                print(f"Expanded permissions: {len(expanded)}")

                # Count .manage permissions
                manage_count = sum(1 for p in permissions if '.manage' in p)
                print(f"Number of .manage permissions: {manage_count}")

                # Show some examples
                manage_perms = [p for p in permissions if '.manage' in p][:5]
                if manage_perms:
                    print(f"Example .manage permissions: {manage_perms}")

                    for mp in manage_perms[:2]:
                        resource = mp.split('.')[0]
                        related = [p for p in expanded if p.startswith(f"{resource}.")]
                        print(f"  {mp} expands to {len(related)} permissions:")
                        print(f"    {related[:8]}...")

    client.close()

    print("\n" + "="*60)
    if all_passed:
        print("✅ All tests PASSED")
    else:
        print("❌ Some tests FAILED")
    print("="*60)

if __name__ == "__main__":
    asyncio.run(test_manage_expansion())
