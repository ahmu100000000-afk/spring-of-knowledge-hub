#!/usr/bin/env python3
"""
Minimal RBAC seeding script to populate permissions and roles for testing
"""

import asyncio
import sys
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
from datetime import datetime

# MongoDB connection
MONGODB_URL = "mongodb://localhost:27017"
DATABASE_NAME = "school_management"


async def seed_minimal_rbac():
    """Seed minimal RBAC data for testing"""
    print("\n" + "="*80)
    print("🌱 Seeding Minimal RBAC Data")
    print("="*80)

    client = AsyncIOMotorClient(MONGODB_URL)
    db = client[DATABASE_NAME]

    try:
        # Define minimal permissions
        permissions = [
            # Student permissions
            {"name": "student.create", "resource": "student", "action": "create", "description": "Create students", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "student.read", "resource": "student", "action": "read", "description": "View students", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "student.update", "resource": "student", "action": "update", "description": "Update students", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "student.delete", "resource": "student", "action": "delete", "description": "Delete students", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "student.manage", "resource": "student", "action": "manage", "description": "Manage all student operations", "is_active": True, "created_at": datetime.utcnow()},

            # Teacher permissions
            {"name": "teacher.create", "resource": "teacher", "action": "create", "description": "Create teachers", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "teacher.read", "resource": "teacher", "action": "read", "description": "View teachers", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "teacher.update", "resource": "teacher", "action": "update", "description": "Update teachers", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "teacher.delete", "resource": "teacher", "action": "delete", "description": "Delete teachers", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "teacher.manage", "resource": "teacher", "action": "manage", "description": "Manage all teacher operations", "is_active": True, "created_at": datetime.utcnow()},

            # User permissions
            {"name": "user.create", "resource": "user", "action": "create", "description": "Create users", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "user.read", "resource": "user", "action": "read", "description": "View users", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "user.update", "resource": "user", "action": "update", "description": "Update users", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "user.delete", "resource": "user", "action": "delete", "description": "Delete users", "is_active": True, "created_at": datetime.utcnow()},
            {"name": "user.manage", "resource": "user", "action": "manage", "description": "Manage all user operations", "is_active": True, "created_at": datetime.utcnow()},
        ]

        # Insert or update permissions
        print("\n📋 Seeding permissions...")
        created_perms = 0
        updated_perms = 0

        for perm in permissions:
            existing = await db.permissions.find_one({"name": perm["name"]})
            if existing:
                await db.permissions.update_one(
                    {"_id": existing["_id"]},
                    {"$set": perm}
                )
                updated_perms += 1
            else:
                await db.permissions.insert_one(perm)
                created_perms += 1

        print(f"   ✅ Created: {created_perms}")
        print(f"   📝 Updated: {updated_perms}")

        # Get all permission names for superadmin
        all_permission_names = [p["name"] for p in permissions]

        # Define roles
        roles = [
            {
                "name": "superadmin",
                "display_name": "Super Administrator",
                "description": "Full system access with all permissions",
                "permissions": all_permission_names,
                "inherits_from": [],
                "branch_specific": False,
                "is_system": True,
                "is_active": True,
                "priority": 1000,
                "created_at": datetime.utcnow()
            },
            {
                "name": "super_admin",
                "display_name": "Super Admin",
                "description": "System administrator",
                "permissions": all_permission_names,
                "inherits_from": [],
                "branch_specific": False,
                "is_system": True,
                "is_active": True,
                "priority": 900,
                "created_at": datetime.utcnow()
            },
            {
                "name": "teacher",
                "display_name": "Teacher",
                "description": "Teacher with limited access",
                "permissions": [
                    "student.read",
                    "teacher.read",
                ],
                "inherits_from": [],
                "branch_specific": True,
                "is_system": True,
                "is_active": True,
                "priority": 500,
                "created_at": datetime.utcnow()
            },
            {
                "name": "student",
                "display_name": "Student",
                "description": "Student with view-only access",
                "permissions": [
                    "student.read",
                ],
                "inherits_from": [],
                "branch_specific": True,
                "is_system": True,
                "is_active": True,
                "priority": 200,
                "created_at": datetime.utcnow()
            }
        ]

        # Insert or update roles
        print("\n👥 Seeding roles...")
        created_roles = 0
        updated_roles = 0

        for role in roles:
            existing = await db.roles.find_one({"name": role["name"]})
            if existing:
                await db.roles.update_one(
                    {"_id": existing["_id"]},
                    {"$set": role}
                )
                updated_roles += 1
                print(f"   📝 Updated: {role['name']} ({role['display_name']})")
            else:
                await db.roles.insert_one(role)
                created_roles += 1
                print(f"   ✅ Created: {role['name']} ({role['display_name']})")

        print(f"\n   ✅ Created: {created_roles}")
        print(f"   📝 Updated: {updated_roles}")

        # Create indexes
        print("\n⚡ Creating indexes...")
        await db.permissions.create_index([("name", 1)], unique=True)
        await db.permissions.create_index([("is_active", 1)])
        await db.roles.create_index([("name", 1)], unique=True)
        await db.roles.create_index([("is_active", 1)])
        print("   ✅ Indexes created")

        # Summary
        total_perms = await db.permissions.count_documents({"is_active": True})
        total_roles = await db.roles.count_documents({"is_active": True})

        print("\n" + "="*80)
        print("📊 SEEDING SUMMARY")
        print("="*80)
        print(f"   Permissions: {total_perms} active")
        print(f"   Roles: {total_roles} active")
        print("\n✅ Minimal RBAC data seeded successfully!")

        return True

    except Exception as e:
        print(f"\n❌ Seeding failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        client.close()


async def main():
    """Run seeding"""
    print("\n")
    print("="*80)
    print("🚀 Minimal RBAC Seeding")
    print("="*80)

    try:
        success = await seed_minimal_rbac()

        if success:
            print("\n" + "="*80)
            print("✅ SEEDING COMPLETE!")
            print("="*80)
            print("\nYou can now run: python3 test_permission_fix.py")
        else:
            print("\n" + "="*80)
            print("❌ SEEDING FAILED")
            print("="*80)

        return success

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
