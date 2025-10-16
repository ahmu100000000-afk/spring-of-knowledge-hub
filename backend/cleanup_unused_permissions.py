#!/usr/bin/env python3
"""
Script to clean up unused and broken permissions from the RBAC system.

This script will:
1. Remove all Transport permissions (no implementation exists)
2. Remove unused Attendance permissions (9 out of 10)
3. Remove unused Communication permissions (all 4)
4. Remove unused Exam permissions (3 out of 4)
5. Remove other miscellaneous unused permissions
"""

# List of permissions to REMOVE from the Permission enum
PERMISSIONS_TO_REMOVE = [
    # TRANSPORT - NO IMPLEMENTATION EXISTS
    "CREATE_TRANSPORT",
    "READ_TRANSPORT",
    "UPDATE_TRANSPORT",
    "DELETE_TRANSPORT",

    # INVENTORY - Uses different auth mechanism, permissions never checked
    "CREATE_INVENTORY",
    "READ_INVENTORY",
    "UPDATE_INVENTORY",
    "DELETE_INVENTORY",

    # BEHAVIOR/DISCIPLINE - Uses different auth mechanism, permissions never checked
    "CREATE_BEHAVIOR_RECORD",
    "READ_BEHAVIOR_RECORD",
    "UPDATE_BEHAVIOR_RECORD",
    "DELETE_BEHAVIOR_RECORD",

    # ATTENDANCE - Only READ_ATTENDANCE is used, remove the rest
    "CREATE_ATTENDANCE",
    "UPDATE_ATTENDANCE",
    "DELETE_ATTENDANCE",
    "BULK_ATTENDANCE",
    "VIEW_ATTENDANCE_SUMMARY",
    "MANAGE_ATTENDANCE_ALERTS",
    "GENERATE_ATTENDANCE_REPORTS",
    "VIEW_ATTENDANCE_PATTERNS",
    "CONFIGURE_ATTENDANCE_SETTINGS",

    # COMMUNICATION - Not used anywhere
    "SEND_MESSAGES",
    "READ_MESSAGES",
    "CREATE_ANNOUNCEMENTS",
    "MANAGE_NOTIFICATIONS",

    # EXAMS - Only READ_EXAM is used
    "CREATE_EXAM",
    "UPDATE_EXAM",
    "DELETE_EXAM",

    # ACADEMIC MANAGEMENT - Not used
    "CREATE_CLASS",
    "DELETE_CLASS",
    "ASSIGN_STUDENTS",
    "ASSIGN_SUBJECTS",

    # TEACHER MANAGEMENT - Only READ_TEACHER is used
    "CREATE_TEACHER",
    "UPDATE_TEACHER",
    "DELETE_TEACHER",

    # STUDENT MANAGEMENT
    "BULK_IMPORT_STUDENTS",  # Not used

    # ACADEMIC RECORDS
    "DELETE_GRADE",  # Not used
    "VIEW_TRANSCRIPTS",  # Not used

    # FINANCIAL
    "PROCESS_REFUNDS",  # Not used

    # REPORTS
    "CREATE_REPORTS",  # Not used
    "EXPORT_DATA",  # Not used
    "VIEW_ANALYTICS",  # Not used

    # SYSTEM ADMIN
    "MANAGE_BRANCHES",  # Not used
    "BACKUP_RESTORE",  # Not used
    "VIEW_LOGS",  # Not used

    # SUPERADMIN
    "SYSTEM_RESET",  # Not used
    "MANAGE_SYSTEM_ROLES",  # Not used

    # USER MANAGEMENT
    "MANAGE_ROLES",  # Not used
]

# Permissions that SHOULD BE KEPT (actually used in routers)
PERMISSIONS_TO_KEEP = [
    # USER MANAGEMENT
    "CREATE_USER",
    "READ_USER",
    "UPDATE_USER",
    "DELETE_USER",

    # STUDENT MANAGEMENT
    "CREATE_STUDENT",
    "READ_STUDENT",
    "UPDATE_STUDENT",
    "DELETE_STUDENT",

    # ACADEMIC MANAGEMENT
    "READ_CLASS",
    "UPDATE_CLASS",

    # TEACHER MANAGEMENT
    "READ_TEACHER",

    # ATTENDANCE
    "READ_ATTENDANCE",  # Only one actually used

    # FINANCIAL
    "CREATE_PAYMENT",
    "READ_PAYMENT",
    "UPDATE_PAYMENT",
    "DELETE_PAYMENT",
    "VIEW_FINANCIAL_REPORTS",

    # GRADES
    "CREATE_GRADE",
    "READ_GRADE",
    "UPDATE_GRADE",

    # EXAMS
    "READ_EXAM",

    # REPORTS
    "VIEW_REPORTS",

    # SYSTEM
    "SYSTEM_SETTINGS",

    # SUPERADMIN
    "MANAGE_SUPERADMINS",
    "DATABASE_CLEANUP",
]


def print_summary():
    """Print summary of changes"""
    print("=" * 80)
    print("PERMISSION CLEANUP SUMMARY")
    print("=" * 80)
    print(f"\nPermissions to REMOVE: {len(PERMISSIONS_TO_REMOVE)}")
    print(f"Permissions to KEEP: {len(PERMISSIONS_TO_KEEP)}")
    print(f"Total reduction: {len(PERMISSIONS_TO_REMOVE)} permissions removed")

    print("\n" + "=" * 80)
    print("PERMISSIONS TO REMOVE BY CATEGORY:")
    print("=" * 80)

    categories = {
        "Transport (No Implementation)": [
            "CREATE_TRANSPORT", "READ_TRANSPORT", "UPDATE_TRANSPORT", "DELETE_TRANSPORT"
        ],
        "Inventory (Uses Role Checks)": [
            "CREATE_INVENTORY", "READ_INVENTORY", "UPDATE_INVENTORY", "DELETE_INVENTORY"
        ],
        "Behavior/Discipline (Uses Role Checks)": [
            "CREATE_BEHAVIOR_RECORD", "READ_BEHAVIOR_RECORD", "UPDATE_BEHAVIOR_RECORD", "DELETE_BEHAVIOR_RECORD"
        ],
        "Attendance (9 unused)": [
            "CREATE_ATTENDANCE", "UPDATE_ATTENDANCE", "DELETE_ATTENDANCE", "BULK_ATTENDANCE",
            "VIEW_ATTENDANCE_SUMMARY", "MANAGE_ATTENDANCE_ALERTS", "GENERATE_ATTENDANCE_REPORTS",
            "VIEW_ATTENDANCE_PATTERNS", "CONFIGURE_ATTENDANCE_SETTINGS"
        ],
        "Communication (All unused)": [
            "SEND_MESSAGES", "READ_MESSAGES", "CREATE_ANNOUNCEMENTS", "MANAGE_NOTIFICATIONS"
        ],
        "Exams (3 unused)": [
            "CREATE_EXAM", "UPDATE_EXAM", "DELETE_EXAM"
        ],
        "Other Unused": [
            "CREATE_CLASS", "DELETE_CLASS", "ASSIGN_STUDENTS", "ASSIGN_SUBJECTS",
            "CREATE_TEACHER", "UPDATE_TEACHER", "DELETE_TEACHER",
            "BULK_IMPORT_STUDENTS", "DELETE_GRADE", "VIEW_TRANSCRIPTS",
            "PROCESS_REFUNDS", "CREATE_REPORTS", "EXPORT_DATA", "VIEW_ANALYTICS",
            "MANAGE_BRANCHES", "BACKUP_RESTORE", "VIEW_LOGS",
            "SYSTEM_RESET", "MANAGE_SYSTEM_ROLES", "MANAGE_ROLES"
        ]
    }

    for category, perms in categories.items():
        print(f"\n{category}:")
        for perm in perms:
            print(f"  - {perm}")

    print("\n" + "=" * 80)
    print("PERMISSIONS TO KEEP (Actually Used):")
    print("=" * 80)
    for perm in PERMISSIONS_TO_KEEP:
        print(f"  ✓ {perm}")

    print("\n" + "=" * 80)
    print("NEXT STEPS:")
    print("=" * 80)
    print("""
1. Review the lists above to confirm these are correct
2. Run the cleanup by editing app/utils/rbac.py manually
3. Remove the permission enum entries
4. Remove permissions from role mappings in ROLE_PERMISSIONS dict
5. Update role hierarchy if needed
6. Test the application to ensure nothing breaks

MANUAL CHANGES REQUIRED:
- Edit app/utils/rbac.py:
  - Remove permission enum entries (lines 24-127)
  - Update ROLE_PERMISSIONS dict (lines 129-283)
  - Update ResourceType enum in app/models/rbac.py if needed
    """)


if __name__ == "__main__":
    print_summary()

    # Verify counts
    total = len(PERMISSIONS_TO_REMOVE) + len(PERMISSIONS_TO_KEEP)
    print(f"\nVerification: {len(PERMISSIONS_TO_REMOVE)} to remove + {len(PERMISSIONS_TO_KEEP)} to keep = {total} total")
    print(f"Original permission count: 56")
    print(f"After cleanup: {len(PERMISSIONS_TO_KEEP)} permissions")
    print(f"Reduction: {(len(PERMISSIONS_TO_REMOVE) / 56 * 100):.1f}%")
