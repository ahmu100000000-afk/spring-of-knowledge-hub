#!/usr/bin/env python3
"""
Add comprehensive permissions to MongoDB
This adds 40+ new permissions for complete RBAC coverage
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

# New comprehensive permissions to add (40 total)
NEW_PERMISSIONS = {
    # Calendar Management (5)
    "calendar.create": {
        "resource": "calendar",
        "action": "create",
        "description": "Create calendar events and academic calendar entries"
    },
    "calendar.read": {
        "resource": "calendar",
        "action": "read",
        "description": "View calendar events and academic calendar"
    },
    "calendar.update": {
        "resource": "calendar",
        "action": "update",
        "description": "Update calendar events and academic calendar entries"
    },
    "calendar.delete": {
        "resource": "calendar",
        "action": "delete",
        "description": "Delete calendar events and academic calendar entries"
    },
    "calendar.manage": {
        "resource": "calendar",
        "action": "manage",
        "description": "Full calendar management (grants all CRUD permissions)"
    },

    # Timetable Management (5)
    "timetable.create": {
        "resource": "timetable",
        "action": "create",
        "description": "Create class timetables and schedules"
    },
    "timetable.read": {
        "resource": "timetable",
        "action": "read",
        "description": "View class timetables and schedules"
    },
    "timetable.update": {
        "resource": "timetable",
        "action": "update",
        "description": "Update class timetables and schedules"
    },
    "timetable.delete": {
        "resource": "timetable",
        "action": "delete",
        "description": "Delete class timetables and schedules"
    },
    "timetable.manage": {
        "resource": "timetable",
        "action": "manage",
        "description": "Full timetable management (grants all CRUD permissions)"
    },

    # Subject Management (5)
    "subject.create": {
        "resource": "subject",
        "action": "create",
        "description": "Create new subjects"
    },
    "subject.read": {
        "resource": "subject",
        "action": "read",
        "description": "View subjects"
    },
    "subject.update": {
        "resource": "subject",
        "action": "update",
        "description": "Update subject information"
    },
    "subject.delete": {
        "resource": "subject",
        "action": "delete",
        "description": "Delete subjects"
    },
    "subject.manage": {
        "resource": "subject",
        "action": "manage",
        "description": "Full subject management (grants all CRUD permissions)"
    },

    # Teacher Management (Complete CRUD - 4, READ already exists)
    "teacher.create": {
        "resource": "teacher",
        "action": "create",
        "description": "Create new teacher accounts"
    },
    "teacher.update": {
        "resource": "teacher",
        "action": "update",
        "description": "Update teacher information"
    },
    "teacher.delete": {
        "resource": "teacher",
        "action": "delete",
        "description": "Delete teacher accounts"
    },
    "teacher.manage": {
        "resource": "teacher",
        "action": "manage",
        "description": "Full teacher management (grants all CRUD permissions)"
    },

    # Communication Management (5)
    "communication.create": {
        "resource": "communication",
        "action": "create",
        "description": "Send communications and announcements"
    },
    "communication.read": {
        "resource": "communication",
        "action": "read",
        "description": "View communications and announcements"
    },
    "communication.update": {
        "resource": "communication",
        "action": "update",
        "description": "Update communications and announcements"
    },
    "communication.delete": {
        "resource": "communication",
        "action": "delete",
        "description": "Delete communications and announcements"
    },
    "communication.manage": {
        "resource": "communication",
        "action": "manage",
        "description": "Full communication management (grants all CRUD permissions)"
    },

    # Discipline Management (5)
    "discipline.create": {
        "resource": "discipline",
        "action": "create",
        "description": "Create discipline records"
    },
    "discipline.read": {
        "resource": "discipline",
        "action": "read",
        "description": "View discipline records"
    },
    "discipline.update": {
        "resource": "discipline",
        "action": "update",
        "description": "Update discipline records"
    },
    "discipline.delete": {
        "resource": "discipline",
        "action": "delete",
        "description": "Delete discipline records"
    },
    "discipline.manage": {
        "resource": "discipline",
        "action": "manage",
        "description": "Full discipline management (grants all CRUD permissions)"
    },

    # Inventory Management (5)
    "inventory.create": {
        "resource": "inventory",
        "action": "create",
        "description": "Create inventory items"
    },
    "inventory.read": {
        "resource": "inventory",
        "action": "read",
        "description": "View inventory items"
    },
    "inventory.update": {
        "resource": "inventory",
        "action": "update",
        "description": "Update inventory items"
    },
    "inventory.delete": {
        "resource": "inventory",
        "action": "delete",
        "description": "Delete inventory items"
    },
    "inventory.manage": {
        "resource": "inventory",
        "action": "manage",
        "description": "Full inventory management (grants all CRUD permissions)"
    },

    # Fee Management (5)
    "fee.create": {
        "resource": "fee",
        "action": "create",
        "description": "Create fee structures and categories"
    },
    "fee.read": {
        "resource": "fee",
        "action": "read",
        "description": "View fee structures and categories"
    },
    "fee.update": {
        "resource": "fee",
        "action": "update",
        "description": "Update fee structures and categories"
    },
    "fee.delete": {
        "resource": "fee",
        "action": "delete",
        "description": "Delete fee structures and categories"
    },
    "fee.manage": {
        "resource": "fee",
        "action": "manage",
        "description": "Full fee management (grants all CRUD permissions)"
    },

    # Report Management (Enhanced - 4)
    "report.create": {
        "resource": "report",
        "action": "create",
        "description": "Generate reports"
    },
    "report.read": {
        "resource": "report",
        "action": "read",
        "description": "View reports"
    },
    "report.export": {
        "resource": "report",
        "action": "export",
        "description": "Export reports to various formats"
    },
    "report.manage": {
        "resource": "report",
        "action": "manage",
        "description": "Full report management (grants all CRUD permissions)"
    },

    # Branch Management (5)
    "branch.create": {
        "resource": "branch",
        "action": "create",
        "description": "Create new branches"
    },
    "branch.read": {
        "resource": "branch",
        "action": "read",
        "description": "View branch information"
    },
    "branch.update": {
        "resource": "branch",
        "action": "update",
        "description": "Update branch information"
    },
    "branch.delete": {
        "resource": "branch",
        "action": "delete",
        "description": "Delete branches"
    },
    "branch.manage": {
        "resource": "branch",
        "action": "manage",
        "description": "Full branch management (grants all CRUD permissions)"
    },
}


async def add_comprehensive_permissions(db):
    """Add comprehensive permissions to MongoDB."""
    print("\n" + "="*80)
    print("📋 ADDING COMPREHENSIVE PERMISSIONS TO MONGODB")
    print("="*80)

    permissions_collection = db.permissions
    created_count = 0
    updated_count = 0
    skipped_count = 0

    for perm_name, perm_data in NEW_PERMISSIONS.items():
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
                skipped_count += 1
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

    total_perms = await permissions_collection.count_documents({"is_active": True})

    print(f"\n📊 Summary:")
    print(f"   ✅ Created: {created_count}")
    print(f"   📝 Updated: {updated_count}")
    print(f"   ⏭️  Skipped: {skipped_count}")
    print(f"   💾 Total Active Permissions in DB: {total_perms}")

    return created_count, updated_count, skipped_count


async def update_admin_roles_with_new_permissions(db):
    """Update admin roles to include new comprehensive permissions."""
    print("\n" + "="*80)
    print("👥 UPDATING ADMIN ROLES WITH COMPREHENSIVE PERMISSIONS")
    print("="*80)

    roles_collection = db.roles
    updated_count = 0

    # Role updates with their new .manage permissions
    role_updates = {
        "hq_admin": [
            # New .manage permissions
            "calendar.manage",
            "timetable.manage",
            "subject.manage",
            "teacher.manage",
            "communication.manage",
            "discipline.manage",
            "inventory.manage",
            "fee.manage",
            "report.manage",
            "branch.manage",
        ],
        "branch_admin": [
            # New .manage permissions (no branch.manage - they can't create branches)
            "calendar.manage",
            "timetable.manage",
            "subject.manage",
            "teacher.manage",
            "communication.manage",
            "discipline.manage",
            "inventory.manage",
            "fee.manage",
            "report.manage",
        ],
        "admin": [
            # Legacy admin role - similar to branch admin
            "calendar.manage",
            "timetable.manage",
            "subject.manage",
            "teacher.manage",
            "communication.manage",
            "discipline.manage",
            "inventory.manage",
            "fee.manage",
            "report.manage",
        ],
        "hq_registrar": [
            # Read permissions for new resources
            "calendar.read",
            "timetable.read",
            "subject.read",
            "communication.read",
            "discipline.read",
            "inventory.read",
            "fee.read",
            "report.read",
            "branch.read",
        ],
        "registrar": [
            # Read permissions for new resources
            "calendar.read",
            "timetable.read",
            "subject.read",
            "communication.read",
            "discipline.read",
            "inventory.read",
            "fee.read",
            "report.read",
        ],
        "teacher": [
            # Read permissions for teaching-relevant resources
            "calendar.read",
            "timetable.read",
            "subject.read",
            "communication.read",
            "discipline.read",
        ],
        "student": [
            # Read permissions for schedules and communication
            "calendar.read",
            "timetable.read",
            "subject.read",
            "communication.read",
        ],
        "parent": [
            # Read permissions for schedules and communication
            "calendar.read",
            "timetable.read",
            "subject.read",
            "communication.read",
            "fee.read",
        ],
    }

    for role_name, new_perms in role_updates.items():
        role = await roles_collection.find_one({"name": role_name})

        if role:
            current_perms = set(role.get("permissions", []))
            # Add new permissions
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
    print("\n" + "="*80)
    print("✅ VERIFICATION")
    print("="*80)

    # Count permissions by resource
    permissions_collection = db.permissions

    resources = [
        "calendar", "timetable", "subject", "teacher", "communication",
        "discipline", "inventory", "fee", "report", "branch"
    ]

    print(f"\n📊 Permissions by Resource:")
    for resource in resources:
        count = await permissions_collection.count_documents({
            "resource": resource,
            "is_active": True
        })
        print(f"   • {resource:20} {count} permissions")

    # Total counts
    total_count = await permissions_collection.count_documents({"is_active": True})
    manage_count = await permissions_collection.count_documents({
        "name": {"$regex": r"\.manage$"},
        "is_active": True
    })

    print(f"\n📋 Overall Stats:")
    print(f"   • Total Active Permissions: {total_count}")
    print(f"   • .manage Permissions: {manage_count}")

    # Show admin role permission counts
    roles_collection = db.roles
    print(f"\n👥 Admin Role Permissions:")
    for role_name in ["hq_admin", "branch_admin", "admin", "hq_registrar", "registrar", "teacher", "student", "parent"]:
        role = await roles_collection.find_one({"name": role_name})
        if role:
            perm_count = len(role.get("permissions", []))
            manage_perms_in_role = [p for p in role.get("permissions", []) if ".manage" in p]
            print(f"   • {role_name:20} {perm_count:3} permissions ({len(manage_perms_in_role):2} .manage)")


async def main():
    """Main execution function."""
    print("\n")
    print("="*80)
    print("🚀 ADDING COMPREHENSIVE PERMISSIONS TO MONGODB")
    print("="*80)
    print(f"📅 Started at: {datetime.utcnow().isoformat()}")

    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    try:
        # Step 1: Add comprehensive permissions
        await add_comprehensive_permissions(db)

        # Step 2: Update admin roles
        await update_admin_roles_with_new_permissions(db)

        # Step 3: Verify
        await verify_results(db)

        print(f"\n📅 Completed at: {datetime.utcnow().isoformat()}")
        print("\n" + "="*80)
        print("✨ COMPREHENSIVE PERMISSIONS SUCCESSFULLY ADDED!")
        print("="*80)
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
