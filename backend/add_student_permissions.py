#!/usr/bin/env python3
"""
Add necessary permissions to the student role
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime

# MongoDB connection
MONGODB_URL = "mongodb://localhost:27017"
DATABASE_NAME = "spring_of_knowledge"


async def add_student_permissions():
    """Add necessary permissions to student role"""
    print("\n" + "="*80)
    print("🔧 Adding Student Role Permissions")
    print("="*80)

    client = AsyncIOMotorClient(MONGODB_URL)
    db = client[DATABASE_NAME]

    try:
        # Student permissions they should have
        student_permissions = [
            "student.read",              # View own student profile
            "announcement.read",         # View announcements
            "notification.read",         # View notifications
            "grade.read",               # View own grades
            "exam.read",                # View exams
            "attendance.read",          # View own attendance
            "class.read",               # View own classes
            "subject.read",             # View subjects
            "assignment.read",          # View assignments
            "timetable.read",           # View timetable
            "payment.read",             # View own payment status
        ]

        print(f"\n📋 Permissions to add: {len(student_permissions)}")
        for perm in student_permissions:
            print(f"   • {perm}")

        # Update student role
        result = await db.roles.update_one(
            {"name": "student"},
            {
                "$set": {
                    "permissions": student_permissions,
                    "updated_at": datetime.utcnow()
                }
            }
        )

        if result.matched_count > 0:
            print(f"\n✅ Student role updated successfully!")
            print(f"   Modified count: {result.modified_count}")

            # Verify the update
            student_role = await db.roles.find_one({"name": "student"})
            if student_role:
                print(f"\n📊 Student role now has {len(student_role.get('permissions', []))} permissions:")
                for perm in student_role.get('permissions', []):
                    print(f"   ✓ {perm}")
        else:
            print("\n❌ Student role not found!")

        # Invalidate permission cache for students
        print("\n🗑️  Invalidating permission cache for students...")
        await db.permission_cache.delete_many({"role": "student"})
        print("   ✅ Cache invalidated")

        return True

    except Exception as e:
        print(f"\n❌ Update failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        client.close()


if __name__ == "__main__":
    success = asyncio.run(add_student_permissions())
    if success:
        print("\n" + "="*80)
        print("✅ STUDENT PERMISSIONS UPDATED!")
        print("="*80)
        print("\nStudents will need to log out and log back in for changes to take effect.")
    else:
        print("\n" + "="*80)
        print("❌ UPDATE FAILED")
        print("="*80)
