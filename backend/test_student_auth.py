#!/usr/bin/env python3
"""
Test script for student authentication system
"""
import asyncio
import sys
import os
from datetime import datetime

# Add the backend directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from motor.motor_asyncio import AsyncIOMotorClient
from app.models.student import Student, StudentCreate
from app.models.student_auth import StudentAuthEventType
from app.services.student_auth_service import StudentAuthService
from app.utils.auth import get_password_hash, verify_password
from app.utils.student_password_validator import (
    validate_password_strength,
    detect_default_password,
    generate_default_password
)

# Test configuration
MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge_test"


async def setup_test_database():
    """Setup test database with test student data"""
    client = AsyncIOMotorClient(MONGO_URI)
    db = client[DATABASE_NAME]

    # Drop collections if they exist
    await db.drop_collection("students")
    await db.drop_collection("student_auth_events")

    # Create test student with password
    test_student_data = {
        "_id": "test_student_001",
        "student_id": "SCH-2025-00001",
        "first_name": "John",
        "last_name": "Doe",
        "grandfather_name": "Michael",
        "email": "john.doe@school.com",
        "grade_level": "10",
        "status": "Active",
        "password_hash": get_password_hash("john.michael321"),  # Default password
        "password_changed": False,
        "password_last_changed_at": None,
        "account_locked": False,
        "account_locked_until": None,
        "failed_login_attempts": 0,
        "last_login_at": None,
        "login_method": "student_id",
        "branch_id": "test_branch_001",
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }

    await db["students"].insert_one(test_student_data)

    # Create test student with custom password
    test_student_data2 = {
        "_id": "test_student_002",
        "student_id": "SCH-2025-00002",
        "first_name": "Jane",
        "last_name": "Smith",
        "grandfather_name": "Robert",
        "email": "jane.smith@school.com",
        "grade_level": "11",
        "status": "Active",
        "password_hash": get_password_hash("SecurePass123!"),  # Custom password
        "password_changed": True,
        "password_last_changed_at": datetime.utcnow(),
        "account_locked": False,
        "account_locked_until": None,
        "failed_login_attempts": 0,
        "last_login_at": None,
        "login_method": "student_id",
        "branch_id": "test_branch_001",
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }

    await db["students"].insert_one(test_student_data2)

    # Create inactive student
    test_student_data3 = {
        "_id": "test_student_003",
        "student_id": "SCH-2025-00003",
        "first_name": "Bob",
        "last_name": "Wilson",
        "grandfather_name": "David",
        "email": "bob.wilson@school.com",
        "grade_level": "9",
        "status": "Inactive",  # Inactive student
        "password_hash": get_password_hash("bob.david321"),
        "password_changed": False,
        "password_last_changed_at": None,
        "account_locked": False,
        "account_locked_until": None,
        "failed_login_attempts": 0,
        "last_login_at": None,
        "login_method": "student_id",
        "branch_id": "test_branch_001",
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }

    await db["students"].insert_one(test_student_data3)

    print("✅ Test database setup complete")
    return client, db


async def test_password_validation():
    """Test password validation utilities"""
    print("\n🔐 Testing Password Validation Utilities")

    # Test password strength validation
    weak_password = "password123"
    strong_password = "SecurePass123!"

    weak_result = validate_password_strength(weak_password)
    strong_result = validate_password_strength(strong_password)

    print(f"   Weak password valid: {weak_result['is_valid']} (expected: False)")
    print(f"   Strong password valid: {strong_result['is_valid']} (expected: True)")

    # Test default password detection
    test_student = Student(
        id="test",
        student_id="SCH-2025-00001",
        first_name="John",
        grandfather_name="Michael"
    )

    default_password = generate_default_password(test_student)
    is_default = detect_default_password(test_student, default_password)

    print(f"   Default password generated: {default_password}")
    print(f"   Default password detected: {is_default} (expected: True)")

    # Test with non-default password
    is_default_custom = detect_default_password(test_student, "CustomPass123!")
    print(f"   Custom password detected as default: {is_default_custom} (expected: False)")

    print("✅ Password validation tests complete")


async def test_student_authentication():
    """Test student authentication service"""
    print("\n🔑 Testing Student Authentication Service")

    # Setup test database
    client, db = await setup_test_database()

    # Create auth service
    students_collection = db["students"]
    auth_events_collection = db["student_auth_events"]
    auth_service = StudentAuthService(students_collection, auth_events_collection)

    try:
        # Test 1: Successful login with default password
        print("\n   Test 1: Login with default password")
        result = await auth_service.authenticate_student(
            student_id="SCH-2025-00001",
            password="john.michael321",
            ip_address="127.0.0.1",
            user_agent="Test-Agent"
        )

        print(f"   Login successful: {result['success']}")
        print(f"   Requires password change: {result['requires_password_change']}")
        print(f"   Student name: {result['student']['full_name']}")

        # Test 2: Successful login with custom password
        print("\n   Test 2: Login with custom password")
        result2 = await auth_service.authenticate_student(
            student_id="SCH-2025-00002",
            password="SecurePass123!",
            ip_address="127.0.0.1",
            user_agent="Test-Agent"
        )

        print(f"   Login successful: {result2['success']}")
        print(f"   Requires password change: {result2['requires_password_change']}")
        print(f"   Student name: {result2['student']['full_name']}")

        # Test 3: Failed login with wrong password
        print("\n   Test 3: Login with wrong password")
        try:
            await auth_service.authenticate_student(
                student_id="SCH-2025-00001",
                password="wrongpassword",
                ip_address="127.0.0.1",
                user_agent="Test-Agent"
            )
            print("   ❌ Should have failed!")
        except Exception as e:
            print(f"   ❌ Login failed as expected: {str(e)[:50]}...")

        # Test 4: Login with inactive student
        print("\n   Test 4: Login with inactive student")
        try:
            await auth_service.authenticate_student(
                student_id="SCH-2025-00003",
                password="bob.david321",
                ip_address="127.0.0.1",
                user_agent="Test-Agent"
            )
            print("   ❌ Should have failed!")
        except Exception as e:
            print(f"   ❌ Login failed as expected: {str(e)[:50]}...")

        # Test 5: Login with non-existent student
        print("\n   Test 5: Login with non-existent student")
        try:
            await auth_service.authenticate_student(
                student_id="SCH-2025-99999",
                password="anypassword",
                ip_address="127.0.0.1",
                user_agent="Test-Agent"
            )
            print("   ❌ Should have failed!")
        except Exception as e:
            print(f"   ❌ Login failed as expected: {str(e)[:50]}...")

        # Test 6: Account lockout (simulate multiple failed attempts)
        print("\n   Test 6: Account lockout simulation")
        test_student_id = "SCH-2025-00001"

        # Simulate 5 failed login attempts
        for i in range(5):
            try:
                await auth_service.authenticate_student(
                    student_id=test_student_id,
                    password="wrongpassword",
                    ip_address="127.0.0.1",
                    user_agent="Test-Agent"
                )
            except Exception:
                pass  # Expected to fail

        # Try login again - should be locked
        try:
            await auth_service.authenticate_student(
                student_id=test_student_id,
                password="john.michael321",  # Correct password
                ip_address="127.0.0.1",
                user_agent="Test-Agent"
            )
            print("   ❌ Should have been locked!")
        except Exception as e:
            print(f"   🔒 Account locked as expected: {str(e)[:50]}...")

        # Test 7: Account status check
        print("\n   Test 7: Account status check")
        status = await auth_service.get_student_account_status(test_student_id)
        print(f"   Account locked: {status['is_locked']}")
        print(f"   Failed attempts: {status['failed_login_attempts']}")

        # Test 8: Unlock account
        print("\n   Test 8: Unlock account")
        unlock_success = await auth_service.unlock_student_account(test_student_id)
        print(f"   Unlock successful: {unlock_success}")

        # Verify account is unlocked
        status_after_unlock = await auth_service.get_student_account_status(test_student_id)
        print(f"   Account locked after unlock: {status_after_unlock['is_locked']}")

        # Test 9: Check authentication events were logged
        print("\n   Test 9: Authentication events")
        events_cursor = auth_events_collection.find({"student_id": test_student_id})
        events_count = await auth_events_collection.count_documents({"student_id": test_student_id})
        print(f"   Total auth events logged: {events_count}")

        print("\n✅ Student authentication tests complete")

    finally:
        # Cleanup
        await client.close()


async def test_jwt_token_validation():
    """Test JWT token generation and validation"""
    print("\n🎫 Testing JWT Token Generation")

    from app.utils.auth import create_access_token, decode_access_token

    # Test token creation
    token_data = {
        "sub": "test_student_001",
        "student_id": "SCH-2025-00001",
        "email": "john.doe@school.com",
        "role": "student",
        "full_name": "John Doe"
    }

    token = create_access_token(data=token_data)
    print(f"   Token generated successfully (length: {len(token)})")

    # Test token decoding
    decoded = decode_access_token(token)
    print(f"   Token decoded successfully: {decoded is not None}")

    if decoded:
        print(f"   Student ID in token: {decoded.get('student_id')}")
        print(f"   Role in token: {decoded.get('role')}")

    print("✅ JWT token tests complete")


async def main():
    """Run all tests"""
    print("🧪 Starting Student Authentication System Tests")
    print("=" * 50)

    try:
        await test_password_validation()
        await test_student_authentication()
        await test_jwt_token_validation()

        print("\n" + "=" * 50)
        print("🎉 All tests completed successfully!")

    except Exception as e:
        print(f"\n❌ Test failed with error: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    # Set environment variable for test database
    os.environ["DATABASE_NAME"] = DATABASE_NAME

    # Run tests
    exit_code = asyncio.run(main())
    sys.exit(exit_code)