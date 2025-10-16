#!/usr/bin/env python3
"""
Quick script to create an admin user directly in MongoDB
"""
import sys
import os
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
from passlib.context import CryptContext

# MongoDB connection
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)

async def create_admin_user():
    """Create an admin user directly in the database."""
    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    try:
        # Check if user already exists
        users_collection = db.users
        existing_user = await users_collection.find_one({"email": "admin@springofknowledge.com"})

        if existing_user:
            print(f"User 'admin@springofknowledge.com' already exists!")
            return str(existing_user["_id"])

        # Create admin user
        hashed_password = hash_password("Admin@123")

        user_doc = {
            "email": "admin@springofknowledge.com",
            "username": "admin",
            "password": hashed_password,
            "full_name": "System Administrator",
            "is_active": True,
            "is_superuser": True,
            "is_verified": True,
            "email_verified": True,
            "role": "supersuperadmin",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "last_login": None
        }

        result = await users_collection.insert_one(user_doc)
        user_id = str(result.inserted_id)

        print(f"✅ Created admin user: admin@springofknowledge.com")
        print(f"   User ID: {user_id}")
        print(f"   Password: Admin@123")

        return user_id

    except Exception as e:
        print(f"❌ Error creating user: {e}")
        return None
    finally:
        client.close()

if __name__ == "__main__":
    import asyncio
    success = asyncio.run(create_admin_user())
    if success:
        print("\n🎉 Admin user created successfully!")
        print("🔑 Login with:")
        print("   Email: admin@springofknowledge.com")
        print("   Password: Admin@123")
    else:
        print("\n❌ Failed to create admin user")
        sys.exit(1)