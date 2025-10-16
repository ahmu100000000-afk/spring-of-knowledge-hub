#!/usr/bin/env python3
"""
Create superadmin with correct password hashing
"""
import asyncio
import sys
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient

# Import the auth utils from the backend
sys.path.append('/Users/ahmed/Documents/GitHub/spring-of-knowledge-hub/backend')
from app.utils.auth import get_password_hash

# Database configuration
MONGODB_URI = "mongodb://localhost:27017"
DATABASE_NAME = "spring_of_knowledge"

async def create_superadmin():
    """Create a superadmin user with correct password hashing"""

    # User details
    email = "swifteasesolutions@gmail.com"
    password = "superadmin"
    full_name = "Mohammed Reshid"
    role = "superadmin"

    print(f"🔧 Connecting to MongoDB at {MONGODB_URI}...")

    try:
        # Connect to MongoDB
        client = AsyncIOMotorClient(MONGODB_URI)
        db = client[DATABASE_NAME]

        print(f"✅ Connected to database: {DATABASE_NAME}")

        # Hash password using the system's auth utils
        hashed_password = get_password_hash(password)
        print(f"✅ Password hashed successfully")

        # Check if user already exists
        existing_user = await db.users.find_one({"email": email})
        if existing_user:
            print(f"⚠️  User {email} already exists!")
            print("Updating existing user with correct password hash...")

            # Update the user with correct password hash
            update_result = await db.users.update_one(
                {"email": email},
                {
                    "$set": {
                        "password": hashed_password,  # Keep 'password' field for compatibility
                        "hashed_password": hashed_password,  # Add 'hashed_password' field
                        "full_name": full_name,
                        "role": role,
                        "is_active": True,
                        "is_verified": True,
                        "updated_at": datetime.utcnow()
                    }
                }
            )

            if update_result.modified_count > 0:
                print(f"✅ User {email} updated successfully with correct password hash")
            else:
                print(f"❌ Failed to update user {email}")
        else:
            print(f"📝 Creating new user: {email}")

            # Create user document with correct password hash
            user_doc = {
                "email": email,
                "password": hashed_password,  # Keep 'password' field for compatibility
                "hashed_password": hashed_password,  # Add 'hashed_password' field
                "full_name": full_name,
                "role": role,
                "is_active": True,
                "is_verified": True,
                "branch_id": None,  # Superadmin can access all branches
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
                "last_login": None,
                "profile_picture": None,
                "phone_number": None
            }

            # Insert the user
            result = await db.users.insert_one(user_doc)

            if result.inserted_id:
                print(f"✅ User {email} created successfully with ID: {result.inserted_id}")
            else:
                print(f"❌ Failed to create user {email}")
                return

        # Verify the user was created/updated
        user_check = await db.users.find_one({"email": email})
        if user_check:
            print(f"✅ Verification successful - User found in database:")
            print(f"   Email: {user_check.get('email')}")
            print(f"   Role: {user_check.get('role')}")
            print(f"   Full Name: {user_check.get('full_name')}")
            print(f"   Active: {user_check.get('is_active')}")
            print(f"   Verified: {user_check.get('is_verified')}")
            print(f"   Has password field: {'password' in user_check}")
            print(f"   Has hashed_password field: {'hashed_password' in user_check}")
        else:
            print(f"❌ Verification failed - User not found in database")

        # Close connection
        client.close()
        print("🔌 Database connection closed")

    except Exception as e:
        print(f"❌ Error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    print("🚀 Creating superadmin with correct password hashing...")
    print("=" * 50)
    asyncio.run(create_superadmin())
    print("=" * 50)
    print("🎉 Script completed!")