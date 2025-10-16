#!/usr/bin/env python3
"""
Add .manage permissions to MongoDB
"""

import sys
import os
import asyncio
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "spring_of_knowledge")

# .manage permissions to add
MANAGE_PERMISSIONS = {
    "user.manage": {
        "resource": "user",
        "action": "manage",
        "description": "Full user management (grants all CRUD permissions)"
    },
    "student.manage": {
        "resource": "student",
        "action": "manage",
        "description": "Full student management (grants all CRUD permissions)"
    },
    "class.manage": {
        "resource": "class",
        "action": "manage",
        "description": "Full class management (grants all CRUD permissions)"
    },
    "payment.manage": {
        "resource": "payment",
        "action": "manage",
        "description": "Full payment management (grants all CRUD permissions)"
    },
    "grade.manage": {
        "resource": "grade",
        "action": "manage",
        "description": "Full grade management (grants all CRUD permissions)"
    },
    "notification.manage": {
        "resource": "notification",
        "action": "manage",
        "description": "Full notification management (grants all CRUD permissions)"
    },
    "announcement.manage": {
        "resource": "announcement",
        "action": "manage",
        "description": "Full announcement management (grants all CRUD permissions)"
    },
    "backup.manage": {
        "resource": "backup",
        "action": "manage",
        "description": "Full backup management (grants all CRUD permissions)"
    },
    "system.manage_permissions": {
        "resource": "system",
        "action": "manage_permissions",
        "description": "Manage system permissions and RBAC configuration"
    },
    "system.manage_roles": {
        "resource": "system",
        "action": "manage_roles",
        "description": "Manage system roles and role assignments"
    },
}


async def add_manage_permissions(db):
    """Add .manage permissions to MongoDB."""
    print("\n" + "="*70)
    print("📋 ADDING .manage PERMISSIONS TO MONGODB")
    print("="*70)

    permissions_collection = db.permissions
    created_count = 0
    updated_count = 0

    for perm_name, perm_data in MANAGE_PERMISSIONS.items():
        existing = await permissions_collection.find_one({"name": perm_name})

        if existing:
            # Update if description changed
            if existing.get("description") != perm_data["description"]:
                await permissions_collection.update_one(
                    {"name": perm_name},
                    {
                        "$set": {
                            "description": perm_data["description"],
                            "updated_at": datetime.utcnow()
                        }
                    }
                )
                print(f"  📝 Updated: {perm_name}")
                updated_count += 1
            else:
                print(f"  ⏭️  Exists: {perm_name}")
        else:
            # Create new permission
            permission = {
                "name": perm_name,
                "resource": perm_data["resource"],
                "action": perm_data["action"],
                "description": perm_data["description"],
                "is_active": True,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }
            await permissions_collection.insert_one(permission)
            print(f"  ✅ Created: {perm_name}")
            created_count += 1

    total_perms = await permissions_collection.count_documents({})

    print(f"\n📊 Summary:")
    print(f"   ✅ Created: {created_count}")
    print(f"   📝 Updated: {updated_count}")
    print(f"   💾 Total Permissions in DB: {total_perms}")

    return created_count, updated_count


async def update_admin_roles(db):
    """Update admin roles to include .manage permissions."""
    print("\n" + "="*70)
    print("👥 UPDATING ADMIN ROLES WITH .manage PERMISSIONS")
    print("="*70)

    roles_collection = db.roles
    updated_count = 0

    # Roles to update with their new .manage permissions
    role_updates = {
        "hq_admin": [
            "user.manage",
            "student.manage",
            "class.manage",
            "payment.manage",
            "grade.manage",
            "notification.manage",
            "announcement.manage",
            "backup.manage",
            "system.manage_permissions",
            "system.manage_roles",
        ],
        "branch_admin": [
            "student.manage",
            "class.manage",
            "payment.manage",
            "grade.manage",
            "notification.manage",
            "announcement.manage",
        ],
        "admin": [
            "student.manage",
            "class.manage",
            "payment.manage",
            "grade.manage",
        ],
    }

    for role_name, new_perms in role_updates.items():
        role = await roles_collection.find_one({"name": role_name})

        if role:
            current_perms = set(role.get("permissions", []))
            # Add new .manage permissions
            updated_perms = list(current_perms | set(new_perms))

            await roles_collection.update_one(
                {"name": role_name},
                {
                    "$set": {
                        "permissions": updated_perms,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            added = len(updated_perms) - len(current_perms)
            print(f"  ✅ {role_name:20} {len(current_perms):3} → {len(updated_perms):3} permissions (+{added})")
            updated_count += 1
        else:
            print(f"  ⚠️  Role '{role_name}' not found")

    print(f"\n📊 Updated {updated_count} roles")
    return updated_count


async def verify_results(db):
    """Verify the changes."""
    print("\n" + "="*70)
    print("✅ VERIFICATION")
    print("="*70)

    # Count .manage permissions
    manage_count = await db.permissions.count_documents({"name": {"$regex": r"\.manage"}})
    total_count = await db.permissions.count_documents({})

    print(f"\n📊 Permissions:")
    print(f"   • Total: {total_count}")
    print(f"   • .manage permissions: {manage_count}")

    # List all .manage permissions
    manage_perms = await db.permissions.find({"name": {"$regex": r"\.manage"}}).sort("name", 1).to_list(None)
    print(f"\n📋 All .manage permissions:")
    for perm in manage_perms:
        print(f"   ✓ {perm['name']}")

    # Show admin role permission counts
    print(f"\n👥 Admin Role Permissions:")
    for role_name in ["hq_admin", "branch_admin", "admin"]:
        role = await db.roles.find_one({"name": role_name})
        if role:
            perm_count = len(role.get("permissions", []))
            manage_perms_in_role = [p for p in role.get("permissions", []) if ".manage" in p]
            print(f"   • {role_name:20} {perm_count:3} permissions ({len(manage_perms_in_role)} .manage)")


async def main():
    """Main execution function."""
    print("\n")
    print("="*70)
    print("🚀 ADDING .manage PERMISSIONS TO MONGODB")
    print("="*70)
    print(f"📅 Started at: {datetime.utcnow().isoformat()}")

    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    try:
        # Step 1: Add .manage permissions
        await add_manage_permissions(db)

        # Step 2: Update admin roles
        await update_admin_roles(db)

        # Step 3: Verify
        await verify_results(db)

        print(f"\n📅 Completed at: {datetime.utcnow().isoformat()}")
        print("\n" + "="*70)
        print("✨ .manage PERMISSIONS SUCCESSFULLY ADDED!")
        print("="*70)
        return True

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        client.close()


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
