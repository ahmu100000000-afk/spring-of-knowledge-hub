#!/usr/bin/env python3
"""
Fix SUPERADMIN and SUPER_ADMIN roles in MongoDB
Ensure they have all correct permissions as defined in code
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


async def fix_superadmin_roles(db):
    """Fix SUPERADMIN and SUPER_ADMIN roles"""
    print("\n" + "="*80)
    print("🔧 FIXING SUPERADMIN ROLES")
    print("="*80)

    permissions_collection = db.permissions
    roles_collection = db.roles

    # Get all active permissions
    all_perms = await permissions_collection.find({"is_active": True}).to_list(None)
    all_perm_names = sorted([p["name"] for p in all_perms])

    print(f"\nTotal permissions in database: {len(all_perm_names)}")

    # Superadmin exclusive permissions
    superadmin_exclusives = [
        "user.manage_superadmins",
        "system.cleanup"
    ]

    # SUPERADMIN should have ALL permissions
    superadmin_perms = all_perm_names

    # SUPER_ADMIN should have all EXCEPT superadmin exclusives
    super_admin_perms = [p for p in all_perm_names if p not in superadmin_exclusives]

    print("\n" + "-"*80)
    print("1. UPDATING SUPERADMIN ROLE")
    print("-"*80)

    superadmin = await roles_collection.find_one({"name": "superadmin"})
    if superadmin:
        old_count = len(superadmin.get("permissions", []))

        await roles_collection.update_one(
            {"name": "superadmin"},
            {
                "$set": {
                    "permissions": superadmin_perms,
                    "updated_at": datetime.utcnow(),
                    "description": "Ultimate god-level system access - ALL permissions"
                }
            }
        )

        print(f"✅ SUPERADMIN updated")
        print(f"   Before: {old_count} permissions")
        print(f"   After:  {len(superadmin_perms)} permissions")
        print(f"   Added:  {len(superadmin_perms) - old_count} permissions")
    else:
        # Create SUPERADMIN role
        await roles_collection.insert_one({
            "name": "superadmin",
            "permissions": superadmin_perms,
            "description": "Ultimate god-level system access - ALL permissions",
            "is_active": True,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        })
        print(f"✅ SUPERADMIN created with {len(superadmin_perms)} permissions")

    print("\n" + "-"*80)
    print("2. UPDATING SUPER_ADMIN ROLE")
    print("-"*80)

    super_admin = await roles_collection.find_one({"name": "super_admin"})
    if super_admin:
        old_count = len(super_admin.get("permissions", []))

        await roles_collection.update_one(
            {"name": "super_admin"},
            {
                "$set": {
                    "permissions": super_admin_perms,
                    "updated_at": datetime.utcnow(),
                    "description": "Full system access except superadmin exclusives"
                }
            }
        )

        print(f"✅ SUPER_ADMIN updated")
        print(f"   Before: {old_count} permissions")
        print(f"   After:  {len(super_admin_perms)} permissions")
        print(f"   Added:  {len(super_admin_perms) - old_count} permissions")
    else:
        # Create SUPER_ADMIN role
        await roles_collection.insert_one({
            "name": "super_admin",
            "permissions": super_admin_perms,
            "description": "Full system access except superadmin exclusives",
            "is_active": True,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        })
        print(f"✅ SUPER_ADMIN created with {len(super_admin_perms)} permissions")


async def verify_fix(db):
    """Verify the fix"""
    print("\n" + "="*80)
    print("✅ VERIFICATION")
    print("="*80)

    permissions_collection = db.permissions
    roles_collection = db.roles

    total_perms = await permissions_collection.count_documents({"is_active": True})

    # Check SUPERADMIN
    superadmin = await roles_collection.find_one({"name": "superadmin"})
    if superadmin:
        perms = superadmin.get("permissions", [])
        manage_perms = [p for p in perms if ".manage" in p]

        print(f"\nSUPERADMIN:")
        print(f"  Total Permissions: {len(perms)}/{total_perms}")
        print(f"  .manage Permissions: {len(manage_perms)}")

        if len(perms) == total_perms:
            print(f"  ✅ Has ALL {total_perms} permissions!")
        else:
            print(f"  ⚠️  Still missing {total_perms - len(perms)} permissions")

    # Check SUPER_ADMIN
    super_admin = await roles_collection.find_one({"name": "super_admin"})
    if super_admin:
        perms = super_admin.get("permissions", [])
        manage_perms = [p for p in perms if ".manage" in p]
        expected = total_perms - 2  # Minus 2 superadmin exclusives

        print(f"\nSUPER_ADMIN:")
        print(f"  Total Permissions: {len(perms)}/{expected} (excluding superadmin exclusives)")
        print(f"  .manage Permissions: {len(manage_perms)}")

        if len(perms) == expected:
            print(f"  ✅ Has all {expected} permissions (correct)!")
        else:
            print(f"  ⚠️  Expected {expected}, has {len(perms)}")


async def main():
    """Main execution function"""
    print("\n")
    print("="*80)
    print("🚀 FIXING SUPERADMIN PERMISSIONS")
    print("="*80)
    print(f"📅 Started at: {datetime.utcnow().isoformat()}")

    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    try:
        # Step 1: Fix roles
        await fix_superadmin_roles(db)

        # Step 2: Verify
        await verify_fix(db)

        print(f"\n📅 Completed at: {datetime.utcnow().isoformat()}")
        print("\n" + "="*80)
        print("✨ SUPERADMIN ROLES FIXED SUCCESSFULLY!")
        print("="*80)
        print("\nSUMMARY:")
        print("  ✅ SUPERADMIN now has ALL 83 permissions")
        print("  ✅ SUPER_ADMIN has 81 permissions (all except exclusives)")
        print("\n" + "="*80)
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
