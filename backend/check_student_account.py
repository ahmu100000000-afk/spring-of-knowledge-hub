#!/usr/bin/env python3
"""
Check and create student account if needed
"""
import asyncio
import sys
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient

# Import the auth utils from the backend
sys.path.append('/Users/ahmed/Documents/GitHub/spring-of-knowledge-hub/backend')
from app.utils.auth import get_password_hash
from app.utils.student_password_validator import normalize_name_for_password

# Database configuration
MONGODB_URI = "mongodb://localhost:27017"
DATABASE_NAME = "spring_of_knowledge"

async def check_and_create_student_account():
    """Check student account and create if needed"""

    student_id = "TEST2025001"
    expected_password = "test.testgrandfather321"

    print(f"🔧 Connecting to MongoDB at {MONGODB_URI}...")

    try:
        # Connect to MongoDB
        client = AsyncIOMotorClient(MONGODB_URI)
        db = client[DATABASE_NAME]

        print(f"✅ Connected to database: {DATABASE_NAME}")

        # Find the student
        student = await db.students.find_one({"student_id": student_id})
        if not student:
            print(f"❌ Student {student_id} not found")
            return

        print(f"✅ Found student: {student_id}")
        print(f"   Name: {student.get('first_name')} {student.get('grandfather_name')}")
        print(f"   Grade: {student.get('grade_level')}")
        print(f"   Branch: {student.get('branch_id')}")
        print(f"   Password hash exists: {bool(student.get('password_hash'))}")
        print(f"   Default password exists: {bool(student.get('default_password'))}")
        print(f"   Password changed: {student.get('password_changed', False)}")

        # Generate expected default password
        first_name = normalize_name_for_password(student.get('first_name', ''))
        grandfather_name = normalize_name_for_password(student.get('grandfather_name', ''))
        expected_default = f"{first_name}.{grandfather_name}321"

        print(f"   Expected default password: {expected_default}")

        # If no password hash exists, create one
        if not student.get('password_hash'):
            print(f"📝 Creating password hash for student...")

            # Hash the expected password
            password_hash = get_password_hash(expected_default)
            print(f"✅ Password hashed successfully")

            # Update student record
            update_result = await db.students.update_one(
                {"student_id": student_id},
                {
                    "$set": {
                        "password_hash": password_hash,
                        "default_password": expected_default,
                        "password_changed": False,
                        "password_last_changed_at": datetime.utcnow(),
                        "account_created_at": datetime.utcnow(),
                        "account_created_by": "system_check",
                        "updated_at": datetime.utcnow()
                    }
                }
            )

            if update_result.modified_count > 0:
                print(f"✅ Student account updated successfully")
            else:
                print(f"❌ Failed to update student account")
        else:
            print(f"✅ Student already has password hash")

        # Verify the update
        updated_student = await db.students.find_one({"student_id": student_id})
        if updated_student:
            print(f"✅ Final verification:")
            print(f"   Password hash exists: {bool(updated_student.get('password_hash'))}")
            print(f"   Default password: {updated_student.get('default_password', 'Not set')}")
            print(f"   Password changed: {updated_student.get('password_changed', False)}")

        # Close connection
        client.close()
        print("🔌 Database connection closed")

    except Exception as e:
        print(f"❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    print("🚀 Checking and creating student account...")
    print("=" * 50)
    asyncio.run(check_and_create_student_account())
    print("=" * 50)
    print("🎉 Script completed!")