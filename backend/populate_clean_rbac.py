#!/usr/bin/env python3
"""
CLEANED UP RBAC Population Script for School Management System

This script populates ONLY the permissions that are actually used in the codebase.
Based on the cleanup performed on October 9, 2025.

Total Permissions: 25 (down from 56)
Unused permissions removed: 31
"""

import sys
import os
import asyncio
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "school_management")


# ============================================================================
# CLEANED PERMISSION DEFINITIONS (Only actively used permissions)
# ============================================================================

PERMISSION_DEFINITIONS = {
    # ===== USER MANAGEMENT (4 permissions) =====
    "user": {
        "create": "Create new users",
        "read": "View user information",
        "update": "Update user information",
        "delete": "Delete users",
        "manage_superadmins": "Manage superadmin users (superadmin only)",
    },

    # ===== STUDENT MANAGEMENT (4 permissions) =====
    "student": {
        "create": "Create new students",
        "read": "View student information",
        "update": "Update student information",
        "delete": "Delete students",
    },

    # ===== CLASS MANAGEMENT (2 permissions) =====
    "class": {
        "read": "View class information",
        "update": "Update class information",
    },

    # ===== TEACHER MANAGEMENT (1 permission) =====
    "teacher": {
        "read": "View teacher information",
    },

    # ===== ATTENDANCE MANAGEMENT (1 permission) =====
    "attendance": {
        "read": "View attendance records",
    },

    # ===== PAYMENT MANAGEMENT (5 permissions) =====
    "payment": {
        "create": "Create new payments",
        "read": "View payment information",
        "update": "Update payment information",
        "delete": "Delete payments",
    },

    # ===== GRADE MANAGEMENT (3 permissions) =====
    "grade": {
        "create": "Create grade entries",
        "read": "View grades",
        "update": "Update grades",
    },

    # ===== EXAM MANAGEMENT (1 permission) =====
    "exam": {
        "read": "View exam information",
    },

    # ===== REPORT MANAGEMENT (2 permissions) =====
    "report": {
        "view": "View reports",
        "financial": "View financial reports",
    },

    # ===== SYSTEM ADMINISTRATION (2 permissions) =====
    "system": {
        "settings": "Manage system settings",
        "cleanup": "Perform database cleanup operations (superadmin only)",
    },
}


# ============================================================================
# ROLE DEFINITIONS WITH CLEANED PERMISSIONS
# ============================================================================

ROLE_DEFINITIONS = {
    # ===== SUPERADMIN =====
    "superadmin": {
        "display_name": "Super Administrator",
        "description": "Full system access with all permissions",
        "is_system": True,
        "priority": 1000,
        "branch_specific": False,
        "permissions": "ALL"  # Special marker for all permissions
    },

    # ===== SUPER_ADMIN (same as SUPERADMIN for backward compatibility) =====
    "super_admin": {
        "display_name": "Super Admin",
        "description": "Full system access except superadmin exclusives",
        "is_system": True,
        "priority": 900,
        "branch_specific": False,
        "permissions": [
            # User Management
            "user.create", "user.read", "user.update", "user.delete",

            # Student Management
            "student.create", "student.read", "student.update", "student.delete",

            # Class Management
            "class.read", "class.update",

            # Teacher Management
            "teacher.read",

            # Attendance
            "attendance.read",

            # Payment Management
            "payment.create", "payment.read", "payment.update", "payment.delete",
            "report.financial",

            # Grades
            "grade.create", "grade.read", "grade.update",

            # Exams
            "exam.read",

            # Reports
            "report.view",

            # System
            "system.settings",
        ]
    },

    # ===== HQ_ADMIN =====
    "hq_admin": {
        "display_name": "HQ Administrator",
        "description": "Headquarters administrator with cross-branch access",
        "is_system": False,
        "priority": 800,
        "branch_specific": False,
        "permissions": [
            "user.create", "user.read", "user.update", "user.delete",
            "student.create", "student.read", "student.update", "student.delete",
            "class.read", "class.update",
            "teacher.read",
            "payment.create", "payment.read", "payment.update", "payment.delete",
            "report.financial",
            "grade.create", "grade.read", "grade.update",
            "attendance.read",
            "exam.read",
            "report.view",
            "system.settings",
        ]
    },

    # ===== BRANCH_ADMIN =====
    "branch_admin": {
        "display_name": "Branch Administrator",
        "description": "Branch-level administrator",
        "is_system": False,
        "priority": 700,
        "branch_specific": True,
        "permissions": [
            "user.create", "user.read", "user.update",
            "student.create", "student.read", "student.update", "student.delete",
            "class.read", "class.update",
            "teacher.read",
            "payment.create", "payment.read", "payment.update", "payment.delete",
            "report.financial",
            "grade.create", "grade.read", "grade.update",
            "attendance.read",
            "exam.read",
            "report.view",
        ]
    },

    # ===== HQ_REGISTRAR =====
    "hq_registrar": {
        "display_name": "HQ Registrar",
        "description": "Headquarters registrar with cross-branch student management",
        "is_system": False,
        "priority": 650,
        "branch_specific": False,
        "permissions": [
            "student.create", "student.read", "student.update",
            "class.read",
            "teacher.read",
            "payment.read", "report.financial",
            "grade.create", "grade.read", "grade.update",
            "attendance.read",
            "exam.read",
            "report.view",
        ]
    },

    # ===== REGISTRAR =====
    "registrar": {
        "display_name": "Registrar",
        "description": "Branch-level registrar",
        "is_system": False,
        "priority": 600,
        "branch_specific": True,
        "permissions": [
            "student.create", "student.read", "student.update",
            "class.read",
            "teacher.read",
            "payment.read",
            "grade.create", "grade.read", "grade.update",
            "attendance.read",
            "exam.read",
            "report.view",
        ]
    },

    # ===== ADMIN (Legacy) =====
    "admin": {
        "display_name": "Administrator",
        "description": "Legacy admin role",
        "is_system": False,
        "priority": 700,
        "branch_specific": True,
        "permissions": [
            "user.create", "user.read", "user.update",
            "student.create", "student.read", "student.update", "student.delete",
            "class.read", "class.update",
            "teacher.read",
            "payment.create", "payment.read", "payment.update",
            "grade.create", "grade.read", "grade.update",
            "attendance.read",
            "exam.read",
            "report.view",
        ]
    },

    # ===== TEACHER =====
    "teacher": {
        "display_name": "Teacher",
        "description": "Classroom teacher",
        "is_system": False,
        "priority": 500,
        "branch_specific": True,
        "permissions": [
            "student.read", "student.update",
            "class.read",
            "teacher.read",
            "payment.read",
            "grade.create", "grade.read", "grade.update",
            "attendance.read",
            "exam.read",
            "report.view",
        ]
    },

    # ===== STUDENT =====
    "student": {
        "display_name": "Student",
        "description": "Student with access to own information",
        "is_system": False,
        "priority": 200,
        "branch_specific": False,
        "permissions": [
            "student.read",
            "class.read",
            "grade.read",
            "attendance.read",
            "exam.read",
        ]
    },

    # ===== PARENT =====
    "parent": {
        "display_name": "Parent/Guardian",
        "description": "Parent with access to children's information",
        "is_system": False,
        "priority": 300,
        "branch_specific": False,
        "permissions": [
            "student.read",
            "class.read",
            "payment.read",
            "grade.read",
            "attendance.read",
            "exam.read",
        ]
    },
}


# ============================================================================
# POPULATION FUNCTIONS
# ============================================================================

async def populate_permissions(db):
    """Populate cleaned permissions in the RBAC system."""
    print("\n" + "="*70)
    print("📋 POPULATING CLEANED PERMISSIONS")
    print("="*70)

    permissions_collection = db.permissions
    created_count = 0
    updated_count = 0

    # Iterate through all resource-action combinations
    for resource, actions in PERMISSION_DEFINITIONS.items():
        for action, description in actions.items():
            permission_name = f"{resource}.{action}"

            # Check if permission already exists
            existing = await permissions_collection.find_one({"name": permission_name})

            if existing:
                # Update description if different
                if existing.get("description") != description:
                    await permissions_collection.update_one(
                        {"name": permission_name},
                        {
                            "$set": {
                                "description": description,
                                "updated_at": datetime.utcnow()
                            }
                        }
                    )
                    print(f"  📝 Updated: {permission_name}")
                    updated_count += 1
            else:
                # Create new permission
                permission = {
                    "name": permission_name,
                    "resource": resource,
                    "action": action,
                    "description": description,
                    "is_active": True,
                    "created_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow()
                }
                await permissions_collection.insert_one(permission)
                print(f"  ✅ Created: {permission_name}")
                created_count += 1

    print(f"\n📊 Permission Summary:")
    print(f"   ✅ Created: {created_count}")
    print(f"   📝 Updated: {updated_count}")

    total_in_db = await permissions_collection.count_documents({})
    print(f"   💾 Database Total: {total_in_db}")

    return created_count, updated_count


async def populate_roles(db):
    """Populate all roles with their cleaned permissions."""
    print("\n" + "="*70)
    print("👥 POPULATING ROLES")
    print("="*70)

    roles_collection = db.roles
    permissions_collection = db.permissions
    created_count = 0
    updated_count = 0

    # Get all permissions for "ALL" marker
    all_permissions = await permissions_collection.find({"is_active": True}).to_list(None)
    all_permission_names = [p["name"] for p in all_permissions]

    for role_name, role_data in ROLE_DEFINITIONS.items():
        # Check if role already exists
        existing = await roles_collection.find_one({"name": role_name})

        # Determine permissions
        if role_data["permissions"] == "ALL":
            permissions = all_permission_names
        else:
            permissions = role_data["permissions"]

        role_doc = {
            "name": role_name,
            "display_name": role_data["display_name"],
            "description": role_data["description"],
            "permissions": permissions,
            "is_system": role_data["is_system"],
            "is_active": True,
            "priority": role_data["priority"],
            "branch_specific": role_data["branch_specific"],
            "updated_at": datetime.utcnow()
        }

        if existing:
            # Update role
            await roles_collection.update_one(
                {"name": role_name},
                {"$set": role_doc}
            )
            print(f"  📝 Updated: {role_name} ({role_data['display_name']}) - {len(permissions)} permissions")
            updated_count += 1
        else:
            # Create new role
            role_doc["created_at"] = datetime.utcnow()
            await roles_collection.insert_one(role_doc)
            print(f"  ✅ Created: {role_name} ({role_data['display_name']}) - {len(permissions)} permissions")
            created_count += 1

    print(f"\n📊 Role Summary:")
    print(f"   ✅ Created: {created_count}")
    print(f"   📝 Updated: {updated_count}")

    total_in_db = await roles_collection.count_documents({})
    print(f"   💾 Database Total: {total_in_db}")

    return created_count, updated_count


async def create_indexes(db):
    """Create database indexes for performance."""
    print("\n" + "="*70)
    print("⚡ CREATING DATABASE INDEXES")
    print("="*70)

    # Permissions indexes
    await db.permissions.create_index("name", unique=True)
    await db.permissions.create_index([("resource", 1), ("action", 1)])
    print("  ✅ Created permissions indexes")

    # Roles indexes
    await db.roles.create_index("name", unique=True)
    await db.roles.create_index("priority")
    print("  ✅ Created roles indexes")

    # User roles indexes
    await db.user_roles.create_index([("user_id", 1), ("role_id", 1)])
    await db.user_roles.create_index("user_id")
    await db.user_roles.create_index("role_id")
    print("  ✅ Created user_roles indexes")

    print("  🎉 All indexes created successfully")


async def print_summary(db):
    """Print final summary of the cleaned RBAC system."""
    print("\n" + "="*70)
    print("📊 FINAL RBAC SYSTEM SUMMARY")
    print("="*70)

    # Count resources
    resources = set()
    async for perm in db.permissions.find():
        resources.add(perm["resource"])

    print(f"\n🔹 Resources: {len(resources)}")
    for resource in sorted(resources):
        count = await db.permissions.count_documents({"resource": resource})
        print(f"   • {resource:15} {count} permissions")

    # Count roles
    total_roles = await db.roles.count_documents({})
    system_roles = await db.roles.count_documents({"is_system": True})
    branch_roles = await db.roles.count_documents({"branch_specific": True})

    print(f"\n🔹 Roles: {total_roles}")
    print(f"   • System Roles: {system_roles}")
    print(f"   • Branch-Specific Roles: {branch_roles}")

    # List all roles
    print(f"\n🔹 Role Details:")
    async for role in db.roles.find().sort("priority", -1):
        perm_count = len(role.get("permissions", []))
        role_type = "System" if role.get("is_system") else "Branch" if role.get("branch_specific") else "Global"
        priority = role.get("priority", 0)
        print(f"   • {role['display_name']:30} [{role_type:8}] Priority: {priority:4} | {perm_count:3} permissions")

    total_permissions = await db.permissions.count_documents({})
    print(f"\n🔹 Total Permissions: {total_permissions}")

    print("\n" + "="*70)
    print("✨ CLEANED RBAC POPULATION COMPLETED SUCCESSFULLY!")
    print("="*70)
    print("\nNote: This system contains only the 25 actively used permissions.")
    print("31 unused/broken permissions were removed during cleanup.")


# ============================================================================
# MAIN EXECUTION
# ============================================================================

async def main():
    """Main execution function."""
    print("\n")
    print("="*70)
    print("🚀 CLEANED RBAC POPULATION FOR SCHOOL MANAGEMENT SYSTEM")
    print("="*70)
    print(f"📅 Started at: {datetime.utcnow().isoformat()}")
    print("\nℹ️  This script populates ONLY the 25 actively used permissions")
    print("   (31 unused permissions have been removed)")

    # Connect to MongoDB
    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    try:
        # Step 1: Populate Permissions
        await populate_permissions(db)

        # Step 2: Populate Roles
        await populate_roles(db)

        # Step 3: Create Indexes
        await create_indexes(db)

        # Step 4: Print Summary
        await print_summary(db)

        print(f"\n📅 Completed at: {datetime.utcnow().isoformat()}")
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
