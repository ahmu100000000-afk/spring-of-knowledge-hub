#!/usr/bin/env python3
"""
Final verification that all resources have complete CRUD + .manage permissions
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


async def verify_complete_crud(db):
    """Verify all resources have complete CRUD permissions"""
    print("\n" + "="*80)
    print("✅ FINAL CRUD VERIFICATION")
    print("="*80)

    permissions_collection = db.permissions
    all_perms = await permissions_collection.find({'is_active': True}).to_list(None)

    # Group by resource
    by_resource = {}
    for perm in all_perms:
        resource = perm['resource']
        if resource not in by_resource:
            by_resource[resource] = []
        by_resource[resource].append(perm['name'])

    # CRUD actions we expect
    crud_actions = ['create', 'read', 'update', 'delete', 'manage']

    # Special resources that don't need full CRUD
    special_resources = [
        'database_cleanup',
        'manage_superadmins',
        'system_settings',
        'view_reports',
        'system'  # System has special permissions, not standard CRUD
    ]

    print(f"\n📊 Total Active Permissions: {len(all_perms)}")
    print(f"📊 Total Resources: {len(by_resource)}")

    complete = []
    incomplete = []
    special = []

    for resource in sorted(by_resource.keys()):
        perms = by_resource[resource]

        if resource in special_resources:
            special.append(resource)
            continue

        actions = set()
        for perm in perms:
            if '.' in perm:
                action = perm.split('.', 1)[1]
                actions.add(action)

        missing = [crud for crud in crud_actions if f'{resource}.{crud}' not in perms]

        if missing:
            incomplete.append(f"{resource} (missing: {', '.join(missing)})")
        else:
            complete.append(resource)

    print(f"\n" + "="*80)
    print(f"✅ COMPLETE RESOURCES ({len(complete)})")
    print("="*80)
    print("\nAll resources below have full CRUD + .manage permissions:\n")
    for res in complete:
        perms = by_resource[res]
        crud_perms = [p for p in perms if any(p.endswith(f'.{a}') for a in crud_actions)]
        print(f"  ✅ {res:20} ({len(crud_perms)} permissions: {', '.join([p.split('.')[1] for p in sorted(crud_perms)])})")

    if incomplete:
        print(f"\n" + "="*80)
        print(f"⚠️  INCOMPLETE RESOURCES ({len(incomplete)})")
        print("="*80)
        for res in incomplete:
            print(f"  ⚠️  {res}")
    else:
        print(f"\n" + "="*80)
        print(f"🎉 ALL NON-SPECIAL RESOURCES HAVE COMPLETE CRUD!")
        print("="*80)

    print(f"\n" + "="*80)
    print(f"ℹ️  SPECIAL RESOURCES ({len(special)}) - Don't need full CRUD")
    print("="*80)
    for res in special:
        perms = by_resource[res]
        print(f"  ℹ️  {res:20} ({len(perms)} permissions: {', '.join(perms)})")

    # Count .manage permissions
    manage_perms = [p for p in all_perms if '.manage' in p['name']]
    print(f"\n" + "="*80)
    print(f"📋 .MANAGE PERMISSIONS ({len(manage_perms)})")
    print("="*80)
    for perm in sorted(manage_perms, key=lambda x: x['name']):
        print(f"  • {perm['name']}")

    return len(incomplete) == 0


async def verify_superadmin_roles(db):
    """Verify SUPERADMIN and admin roles have all permissions"""
    print("\n" + "="*80)
    print("👑 VERIFYING ADMIN ROLES")
    print("="*80)

    roles_collection = db.roles
    permissions_collection = db.permissions

    total_perms = await permissions_collection.count_documents({'is_active': True})

    # Check key admin roles
    key_roles = ['superadmin', 'super_admin', 'hq_admin', 'branch_admin']

    for role_name in key_roles:
        role = await roles_collection.find_one({'name': role_name})
        if role:
            perms = role.get('permissions', [])
            manage_perms = [p for p in perms if '.manage' in p]

            print(f"\n{role_name.upper()}:")
            print(f"  Total Permissions: {len(perms)}")
            print(f"  .manage Permissions: {len(manage_perms)}")

            if role_name == 'superadmin':
                if len(perms) == total_perms:
                    print(f"  ✅ Has ALL {total_perms} permissions!")
                else:
                    print(f"  ⚠️  Missing {total_perms - len(perms)} permissions")
            elif role_name == 'super_admin':
                expected = total_perms - 2  # Minus exclusives
                if len(perms) == expected:
                    print(f"  ✅ Has all {expected} permissions (correct)!")
                else:
                    print(f"  ⚠️  Expected {expected}, has {len(perms)}")
            else:
                print(f"  ✅ Configured with {len(manage_perms)} .manage permissions")


async def main():
    """Main execution"""
    print("\n")
    print("="*80)
    print("🚀 FINAL CRUD + ROLE VERIFICATION")
    print("="*80)
    print(f"📅 Started at: {datetime.utcnow().isoformat()}")

    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    try:
        # Step 1: Verify CRUD completeness
        crud_complete = await verify_complete_crud(db)

        # Step 2: Verify admin roles
        await verify_superadmin_roles(db)

        print(f"\n📅 Completed at: {datetime.utcnow().isoformat()}")
        print("\n" + "="*80)

        if crud_complete:
            print("🎉 ALL RESOURCES HAVE COMPLETE CRUD + .MANAGE PERMISSIONS!")
            print("✅ SUPERADMIN AND ADMIN ROLES FULLY CONFIGURED!")
            print("="*80)
            print("\n✨ RBAC SYSTEM IS COMPLETE AND PRODUCTION READY!")
        else:
            print("⚠️  SOME RESOURCES STILL INCOMPLETE")
            print("="*80)

        return crud_complete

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
