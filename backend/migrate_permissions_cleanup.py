#!/usr/bin/env python3
"""
Permission Cleanup and Role Assignment Migration Script

This script:
1. Removes all legacy permissions from the database
2. Creates clean permission structure based on FRONTEND_PERMISSION_REFERENCE.json
3. Assigns proper permissions to each role according to their level
4. Cleans up old role definitions and creates new ones
"""

import asyncio
import json
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime
from bson import ObjectId
import os
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "spring_of_knowledge")

# Modern permission structure based on FRONTEND_PERMISSION_REFERENCE.json
# All 108 permissions following the {resource}.{action} pattern
MODERN_PERMISSIONS = [
    # User Management (6 permissions)
    {"name": "user.create", "resource": "user", "action": "create", "description": "Create new users"},
    {"name": "user.read", "resource": "user", "action": "read", "description": "View users"},
    {"name": "user.update", "resource": "user", "action": "update", "description": "Update user information"},
    {"name": "user.delete", "resource": "user", "action": "delete", "description": "Delete users"},
    {"name": "user.manage", "resource": "user", "action": "manage", "description": "Full user management (grants all CRUD)"},
    {"name": "user.manage_superadmins", "resource": "user", "action": "manage_superadmins", "description": "Manage superadmin users (SUPERADMIN exclusive)"},

    # Student Management (5 permissions)
    {"name": "student.create", "resource": "student", "action": "create", "description": "Create new students"},
    {"name": "student.read", "resource": "student", "action": "read", "description": "View students"},
    {"name": "student.update", "resource": "student", "action": "update", "description": "Update student information"},
    {"name": "student.delete", "resource": "student", "action": "delete", "description": "Delete students"},
    {"name": "student.manage", "resource": "student", "action": "manage", "description": "Full student management (grants all CRUD)"},

    # Class Management (5 permissions)
    {"name": "class.create", "resource": "class", "action": "create", "description": "Create new classes"},
    {"name": "class.read", "resource": "class", "action": "read", "description": "View classes"},
    {"name": "class.update", "resource": "class", "action": "update", "description": "Update class information"},
    {"name": "class.delete", "resource": "class", "action": "delete", "description": "Delete classes"},
    {"name": "class.manage", "resource": "class", "action": "manage", "description": "Full class management (grants all CRUD)"},

    # Teacher Management (5 permissions)
    {"name": "teacher.create", "resource": "teacher", "action": "create", "description": "Create new teachers"},
    {"name": "teacher.read", "resource": "teacher", "action": "read", "description": "View teachers"},
    {"name": "teacher.update", "resource": "teacher", "action": "update", "description": "Update teacher information"},
    {"name": "teacher.delete", "resource": "teacher", "action": "delete", "description": "Delete teachers"},
    {"name": "teacher.manage", "resource": "teacher", "action": "manage", "description": "Full teacher management (grants all CRUD)"},

    # Attendance Management (5 permissions)
    {"name": "attendance.create", "resource": "attendance", "action": "create", "description": "Record attendance"},
    {"name": "attendance.read", "resource": "attendance", "action": "read", "description": "View attendance records"},
    {"name": "attendance.update", "resource": "attendance", "action": "update", "description": "Update attendance records"},
    {"name": "attendance.delete", "resource": "attendance", "action": "delete", "description": "Delete attendance records"},
    {"name": "attendance.manage", "resource": "attendance", "action": "manage", "description": "Full attendance management (grants all CRUD)"},

    # Payment Management (5 permissions)
    {"name": "payment.create", "resource": "payment", "action": "create", "description": "Create payment records"},
    {"name": "payment.read", "resource": "payment", "action": "read", "description": "View payment records"},
    {"name": "payment.update", "resource": "payment", "action": "update", "description": "Update payment records"},
    {"name": "payment.delete", "resource": "payment", "action": "delete", "description": "Delete payment records"},
    {"name": "payment.manage", "resource": "payment", "action": "manage", "description": "Full payment management (grants all CRUD)"},

    # Grade Management (5 permissions)
    {"name": "grade.create", "resource": "grade", "action": "create", "description": "Create grade records"},
    {"name": "grade.read", "resource": "grade", "action": "read", "description": "View grades"},
    {"name": "grade.update", "resource": "grade", "action": "update", "description": "Update grades"},
    {"name": "grade.delete", "resource": "grade", "action": "delete", "description": "Delete grades"},
    {"name": "grade.manage", "resource": "grade", "action": "manage", "description": "Full grade management (grants all CRUD)"},

    # Exam Management (5 permissions)
    {"name": "exam.create", "resource": "exam", "action": "create", "description": "Create exams"},
    {"name": "exam.read", "resource": "exam", "action": "read", "description": "View exams"},
    {"name": "exam.update", "resource": "exam", "action": "update", "description": "Update exams"},
    {"name": "exam.delete", "resource": "exam", "action": "delete", "description": "Delete exams"},
    {"name": "exam.manage", "resource": "exam", "action": "manage", "description": "Full exam management (grants all CRUD)"},

    # Calendar Management (5 permissions)
    {"name": "calendar.create", "resource": "calendar", "action": "create", "description": "Create calendar events"},
    {"name": "calendar.read", "resource": "calendar", "action": "read", "description": "View calendar"},
    {"name": "calendar.update", "resource": "calendar", "action": "update", "description": "Update calendar events"},
    {"name": "calendar.delete", "resource": "calendar", "action": "delete", "description": "Delete calendar events"},
    {"name": "calendar.manage", "resource": "calendar", "action": "manage", "description": "Full calendar management (grants all CRUD)"},

    # Timetable Management (5 permissions)
    {"name": "timetable.create", "resource": "timetable", "action": "create", "description": "Create timetables"},
    {"name": "timetable.read", "resource": "timetable", "action": "read", "description": "View timetables"},
    {"name": "timetable.update", "resource": "timetable", "action": "update", "description": "Update timetables"},
    {"name": "timetable.delete", "resource": "timetable", "action": "delete", "description": "Delete timetables"},
    {"name": "timetable.manage", "resource": "timetable", "action": "manage", "description": "Full timetable management (grants all CRUD)"},

    # Subject Management (5 permissions)
    {"name": "subject.create", "resource": "subject", "action": "create", "description": "Create subjects"},
    {"name": "subject.read", "resource": "subject", "action": "read", "description": "View subjects"},
    {"name": "subject.update", "resource": "subject", "action": "update", "description": "Update subjects"},
    {"name": "subject.delete", "resource": "subject", "action": "delete", "description": "Delete subjects"},
    {"name": "subject.manage", "resource": "subject", "action": "manage", "description": "Full subject management (grants all CRUD)"},

    # Communication Management (5 permissions)
    {"name": "communication.create", "resource": "communication", "action": "create", "description": "Create communications"},
    {"name": "communication.read", "resource": "communication", "action": "read", "description": "View communications"},
    {"name": "communication.update", "resource": "communication", "action": "update", "description": "Update communications"},
    {"name": "communication.delete", "resource": "communication", "action": "delete", "description": "Delete communications"},
    {"name": "communication.manage", "resource": "communication", "action": "manage", "description": "Full communication management (grants all CRUD)"},

    # Discipline Management (5 permissions)
    {"name": "discipline.create", "resource": "discipline", "action": "create", "description": "Create discipline records"},
    {"name": "discipline.read", "resource": "discipline", "action": "read", "description": "View discipline records"},
    {"name": "discipline.update", "resource": "discipline", "action": "update", "description": "Update discipline records"},
    {"name": "discipline.delete", "resource": "discipline", "action": "delete", "description": "Delete discipline records"},
    {"name": "discipline.manage", "resource": "discipline", "action": "manage", "description": "Full discipline management (grants all CRUD)"},

    # Inventory Management (5 permissions)
    {"name": "inventory.create", "resource": "inventory", "action": "create", "description": "Create inventory items"},
    {"name": "inventory.read", "resource": "inventory", "action": "read", "description": "View inventory"},
    {"name": "inventory.update", "resource": "inventory", "action": "update", "description": "Update inventory items"},
    {"name": "inventory.delete", "resource": "inventory", "action": "delete", "description": "Delete inventory items"},
    {"name": "inventory.manage", "resource": "inventory", "action": "manage", "description": "Full inventory management (grants all CRUD)"},

    # Fee Management (5 permissions)
    {"name": "fee.create", "resource": "fee", "action": "create", "description": "Create fee structures"},
    {"name": "fee.read", "resource": "fee", "action": "read", "description": "View fee structures"},
    {"name": "fee.update", "resource": "fee", "action": "update", "description": "Update fee structures"},
    {"name": "fee.delete", "resource": "fee", "action": "delete", "description": "Delete fee structures"},
    {"name": "fee.manage", "resource": "fee", "action": "manage", "description": "Full fee management (grants all CRUD)"},

    # Report Management (8 permissions)
    {"name": "report.create", "resource": "report", "action": "create", "description": "Create reports"},
    {"name": "report.read", "resource": "report", "action": "read", "description": "View reports"},
    {"name": "report.update", "resource": "report", "action": "update", "description": "Update reports"},
    {"name": "report.delete", "resource": "report", "action": "delete", "description": "Delete reports"},
    {"name": "report.manage", "resource": "report", "action": "manage", "description": "Full report management (grants all CRUD)"},
    {"name": "report.export", "resource": "report", "action": "export", "description": "Export reports"},
    {"name": "report.financial", "resource": "report", "action": "financial", "description": "View financial reports"},
    {"name": "report.view", "resource": "report", "action": "view", "description": "View reports (legacy)"},

    # Branch Management (5 permissions)
    {"name": "branch.create", "resource": "branch", "action": "create", "description": "Create branches"},
    {"name": "branch.read", "resource": "branch", "action": "read", "description": "View branches"},
    {"name": "branch.update", "resource": "branch", "action": "update", "description": "Update branches"},
    {"name": "branch.delete", "resource": "branch", "action": "delete", "description": "Delete branches"},
    {"name": "branch.manage", "resource": "branch", "action": "manage", "description": "Full branch management (grants all CRUD)"},

    # Notification Management (5 permissions)
    {"name": "notification.create", "resource": "notification", "action": "create", "description": "Create notifications"},
    {"name": "notification.read", "resource": "notification", "action": "read", "description": "View notifications"},
    {"name": "notification.update", "resource": "notification", "action": "update", "description": "Update notifications"},
    {"name": "notification.delete", "resource": "notification", "action": "delete", "description": "Delete notifications"},
    {"name": "notification.manage", "resource": "notification", "action": "manage", "description": "Full notification management (grants all CRUD)"},

    # Announcement Management (5 permissions)
    {"name": "announcement.create", "resource": "announcement", "action": "create", "description": "Create announcements"},
    {"name": "announcement.read", "resource": "announcement", "action": "read", "description": "View announcements"},
    {"name": "announcement.update", "resource": "announcement", "action": "update", "description": "Update announcements"},
    {"name": "announcement.delete", "resource": "announcement", "action": "delete", "description": "Delete announcements"},
    {"name": "announcement.manage", "resource": "announcement", "action": "manage", "description": "Full announcement management (grants all CRUD)"},

    # Backup Management (5 permissions)
    {"name": "backup.create", "resource": "backup", "action": "create", "description": "Create backups"},
    {"name": "backup.read", "resource": "backup", "action": "read", "description": "View backups"},
    {"name": "backup.update", "resource": "backup", "action": "update", "description": "Update backup settings"},
    {"name": "backup.delete", "resource": "backup", "action": "delete", "description": "Delete backups"},
    {"name": "backup.manage", "resource": "backup", "action": "manage", "description": "Full backup management (grants all CRUD)"},

    # System Administration (4 permissions)
    {"name": "system.settings", "resource": "system", "action": "settings", "description": "Manage system settings"},
    {"name": "system.manage_permissions", "resource": "system", "action": "manage_permissions", "description": "Manage permissions"},
    {"name": "system.manage_roles", "resource": "system", "action": "manage_roles", "description": "Manage roles"},
    {"name": "system.cleanup", "resource": "system", "action": "cleanup", "description": "Perform database cleanup (SUPERADMIN exclusive)"},
]

# Role definitions with their assigned permissions
ROLE_PERMISSIONS = {
    "superadmin": {
        "display_name": "Super Administrator",
        "description": "Ultimate god-level system access - ALL permissions",
        "level": 110,
        "branch_specific": False,
        "permissions": [p["name"] for p in MODERN_PERMISSIONS],  # ALL 108 permissions
    },
    "super_admin": {
        "display_name": "Super Admin",
        "description": "Full system access except superadmin exclusives",
        "level": 100,
        "branch_specific": False,
        "permissions": [p["name"] for p in MODERN_PERMISSIONS if p["name"] not in ["user.manage_superadmins", "system.cleanup"]],  # 106 permissions
    },
    "hq_admin": {
        "display_name": "HQ Administrator",
        "description": "Full administration access across all branches",
        "level": 90,
        "branch_specific": False,
        "permissions": [
            # All .manage permissions (20)
            "user.manage", "student.manage", "class.manage", "teacher.manage", "attendance.manage",
            "payment.manage", "grade.manage", "exam.manage", "calendar.manage", "timetable.manage",
            "subject.manage", "communication.manage", "discipline.manage", "inventory.manage", "fee.manage",
            "report.manage", "branch.manage", "notification.manage", "announcement.manage", "backup.manage",
            # System permissions (3)
            "system.settings", "system.manage_permissions", "system.manage_roles",
        ],
    },
    "branch_admin": {
        "display_name": "Branch Administrator",
        "description": "Full administration within their branch only",
        "level": 80,
        "branch_specific": True,
        "permissions": [
            # All .manage permissions except branch.manage and system permissions (17)
            "user.manage", "student.manage", "class.manage", "teacher.manage", "attendance.manage",
            "payment.manage", "grade.manage", "exam.manage", "calendar.manage", "timetable.manage",
            "subject.manage", "communication.manage", "discipline.manage", "inventory.manage", "fee.manage",
            "report.manage", "notification.manage", "announcement.manage", "backup.manage",
        ],
    },
    "hq_registrar": {
        "display_name": "HQ Registrar",
        "description": "HQ-level registrar permissions",
        "level": 70,
        "branch_specific": False,
        "permissions": [
            # Read all, create/update students, grades, classes
            "user.read", "student.create", "student.read", "student.update",
            "class.read", "class.update", "teacher.read",
            "attendance.read", "payment.read", "grade.create", "grade.read", "grade.update",
            "exam.read", "calendar.read", "timetable.read", "subject.read",
            "communication.read", "discipline.read", "inventory.read", "fee.read",
            "report.read", "branch.read", "notification.read", "announcement.read",
        ],
    },
    "registrar": {
        "display_name": "Registrar",
        "description": "Branch-level registrar permissions",
        "level": 60,
        "branch_specific": True,
        "permissions": [
            # Same as HQ registrar but branch-limited
            "user.read", "student.create", "student.read", "student.update",
            "class.read", "class.update", "teacher.read",
            "attendance.read", "payment.read", "grade.create", "grade.read", "grade.update",
            "exam.read", "calendar.read", "timetable.read", "subject.read",
            "communication.read", "discipline.read", "inventory.read", "fee.read",
            "report.read", "notification.read", "announcement.read",
        ],
    },
    "admin": {
        "display_name": "Admin (Legacy)",
        "description": "Legacy admin role - similar to branch admin",
        "level": 70,
        "branch_specific": True,
        "permissions": [
            # Same as branch_admin for backward compatibility
            "user.manage", "student.manage", "class.manage", "teacher.manage", "attendance.manage",
            "payment.manage", "grade.manage", "exam.manage", "calendar.manage", "timetable.manage",
            "subject.manage", "communication.manage", "discipline.manage", "inventory.manage", "fee.manage",
            "report.manage", "notification.manage", "announcement.manage",
        ],
    },
    "teacher": {
        "display_name": "Teacher",
        "description": "Teacher permissions for academic tasks",
        "level": 50,
        "branch_specific": True,
        "permissions": [
            # Read access + create/update grades, attendance, discipline
            "student.read", "class.read", "teacher.read",
            "attendance.create", "attendance.read", "attendance.update",
            "grade.create", "grade.read", "grade.update",
            "exam.read", "calendar.read", "timetable.read", "subject.read",
            "communication.create", "communication.read",
            "discipline.create", "discipline.read",
            "report.read", "notification.read", "announcement.read",
        ],
    },
    "student": {
        "display_name": "Student",
        "description": "Student read-only access",
        "level": 20,
        "branch_specific": False,
        "permissions": [
            # Read-only own data
            "student.read", "class.read",
            "attendance.read", "grade.read", "exam.read",
            "calendar.read", "timetable.read", "subject.read",
            "communication.read", "discipline.read",
            "notification.read", "announcement.read",
        ],
    },
    "parent": {
        "display_name": "Parent",
        "description": "Parent portal access",
        "level": 30,
        "branch_specific": False,
        "permissions": [
            # Read-only children's data + create payments
            "student.read", "class.read",
            "attendance.read", "payment.create", "payment.read",
            "grade.read", "exam.read",
            "calendar.read", "timetable.read",
            "communication.create", "communication.read",
            "discipline.read", "fee.read",
            "notification.read", "announcement.read",
        ],
    },
}


async def main():
    print("=" * 80)
    print("Permission Cleanup and Role Assignment Migration")
    print("=" * 80)

    client = AsyncIOMotorClient(MONGO_URI)
    db = client[DATABASE_NAME]

    permissions_collection = db["permissions"]
    roles_collection = db["roles"]
    users_collection = db["users"]

    print("\n📊 Current State:")
    old_permission_count = await permissions_collection.count_documents({})
    old_role_count = await roles_collection.count_documents({})
    print(f"   - Permissions in database: {old_permission_count}")
    print(f"   - Roles in database: {old_role_count}")

    # Step 1: Backup current state
    print("\n💾 Step 1: Creating backup...")
    backup_data = {
        "permissions": await permissions_collection.find().to_list(None),
        "roles": await roles_collection.find().to_list(None),
        "timestamp": datetime.utcnow().isoformat()
    }
    with open(f"/tmp/permission_backup_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json", "w") as f:
        json.dump(backup_data, f, indent=2, default=str)
    print("   ✅ Backup created in /tmp/")

    # Step 2: Clear old permissions
    print("\n🗑️  Step 2: Removing ALL legacy permissions...")
    delete_result = await permissions_collection.delete_many({})
    print(f"   ✅ Deleted {delete_result.deleted_count} legacy permissions")

    # Step 3: Insert modern permissions
    print("\n✨ Step 3: Inserting modern permission structure...")
    permission_docs = []
    for perm in MODERN_PERMISSIONS:
        permission_docs.append({
            **perm,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "is_active": True,
            "is_system": True
        })

    if permission_docs:
        result = await permissions_collection.insert_many(permission_docs)
        print(f"   ✅ Inserted {len(result.inserted_ids)} modern permissions")

    # Create a mapping of permission names to ObjectIds
    permission_map = {}
    async for perm in permissions_collection.find():
        permission_map[perm["name"]] = perm["_id"]

    # Step 4: Deactivate old roles
    print("\n📝 Step 4: Deactivating old roles...")
    await roles_collection.update_many({}, {"$set": {"is_active": False, "updated_at": datetime.utcnow()}})
    print("   ✅ All old roles deactivated")

    # Step 5: Create/Update role definitions
    print("\n🎭 Step 5: Creating modern role definitions...")
    for role_name, role_data in ROLE_PERMISSIONS.items():
        # Convert permission names to ObjectIds
        permission_ids = [permission_map[perm_name] for perm_name in role_data["permissions"] if perm_name in permission_map]

        role_doc = {
            "name": role_name,
            "display_name": role_data["display_name"],
            "description": role_data["description"],
            "branch_specific": role_data["branch_specific"],
            "branch_id": None,
            "permissions": permission_ids,
            "is_active": True,
            "is_system": True,
            "priority": role_data["level"],
            "updated_at": datetime.utcnow()
        }

        # Check if role exists
        existing_role = await roles_collection.find_one({"name": role_name})
        if existing_role:
            # Update existing role
            await roles_collection.update_one(
                {"name": role_name},
                {"$set": role_doc}
            )
            print(f"   ✅ Updated role: {role_name} ({role_data['display_name']}) - {len(permission_ids)} permissions")
        else:
            # Create new role
            role_doc["created_at"] = datetime.utcnow()
            await roles_collection.insert_one(role_doc)
            print(f"   ✅ Created role: {role_name} ({role_data['display_name']}) - {len(permission_ids)} permissions")

    # Step 6: Update users who had supersuperadmin role
    print("\n👥 Step 6: Normalizing user roles...")
    supersuperadmin_users = await users_collection.count_documents({"role": "supersuperadmin"})
    if supersuperadmin_users > 0:
        await users_collection.update_many(
            {"role": "supersuperadmin"},
            {"$set": {"role": "superadmin", "updated_at": datetime.utcnow()}}
        )
        print(f"   ✅ Migrated {supersuperadmin_users} supersuperadmin users to superadmin")

    # Step 7: Verify final state
    print("\n✅ Step 7: Verification...")
    final_permission_count = await permissions_collection.count_documents({"is_active": True})
    final_role_count = await roles_collection.count_documents({"is_active": True})
    print(f"   - Active Permissions: {final_permission_count}")
    print(f"   - Active Roles: {final_role_count}")

    # Print role summaries
    print("\n📋 Role Permission Summary:")
    for role_name in ROLE_PERMISSIONS.keys():
        role = await roles_collection.find_one({"name": role_name, "is_active": True})
        if role:
            print(f"   - {role['display_name']:30} {len(role['permissions']):3} permissions")

    print("\n" + "=" * 80)
    print("✅ Migration Completed Successfully!")
    print("=" * 80)
    print("\n📌 Next Steps:")
    print("   1. Verify permissions in the admin panel")
    print("   2. Test user access across different roles")
    print("   3. Check frontend permission-based UI rendering")
    print("   4. Review audit logs for any access issues")

    client.close()


if __name__ == "__main__":
    asyncio.run(main())
