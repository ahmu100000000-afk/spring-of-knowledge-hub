#!/usr/bin/env python3
"""
Create Super Super Admin Account with Full RBAC Permissions

This script creates a supersuperadmin account with all permissions assigned through the RBAC system.
It can be used to bootstrap the system or create an emergency admin account.

Usage:
    python3 create_supersuperadmin_rbac.py
    python3 create_supersuperadmin_rbac.py --email admin@example.com --password securepass123
"""

import sys
import os
import asyncio
import argparse
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from passlib.context import CryptContext

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)


async def ensure_superadmin_role_exists(db):
    """Ensure the superadmin role exists in the database."""
    print("\n📋 Checking superadmin role...")

    roles_collection = db.roles
    permissions_collection = db.permissions

    # Get all permissions
    all_permissions = await permissions_collection.find({"is_active": True}).to_list(None)
    all_permission_names = [p["name"] for p in all_permissions]

    print(f"   Found {len(all_permission_names)} active permissions in database")

    # Check if superadmin role exists
    superadmin_role = await roles_collection.find_one({"name": "superadmin"})

    if superadmin_role:
        print(f"   ✅ Superadmin role exists with {len(superadmin_role.get('permissions', []))} permissions")

        # Update permissions to include all
        await roles_collection.update_one(
            {"name": "superadmin"},
            {
                "$set": {
                    "permissions": all_permission_names,
                    "updated_at": datetime.utcnow()
                }
            }
        )
        print(f"   📝 Updated superadmin role with all {len(all_permission_names)} permissions")
        return "superadmin"
    else:
        # Create superadmin role
        superadmin_doc = {
            "name": "superadmin",
            "display_name": "Super Administrator",
            "description": "Full system access with all permissions across all branches",
            "permissions": all_permission_names,
            "is_system": True,
            "is_active": True,
            "priority": 1000,
            "branch_specific": False,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }
        await roles_collection.insert_one(superadmin_doc)
        print(f"   ✅ Created superadmin role with {len(all_permission_names)} permissions")
        return "superadmin"


async def create_supersuperadmin_user(db, email: str, password: str, username: str, full_name: str):
    """Create a supersuperadmin user account."""
    print("\n👤 Creating supersuperadmin user account...")

    users_collection = db.users

    # Check if user already exists
    existing_user = await users_collection.find_one({"email": email})

    if existing_user:
        print(f"   ⚠️  User with email '{email}' already exists!")
        print(f"   User ID: {existing_user['_id']}")
        print(f"   Username: {existing_user.get('username', 'N/A')}")
        print(f"   Full Name: {existing_user.get('full_name', 'N/A')}")

        # Ask if user wants to update the password
        try:
            response = input("\n   Do you want to update the password for this user? (yes/no): ").strip().lower()
            if response in ['yes', 'y']:
                hashed_password = hash_password(password)
                await users_collection.update_one(
                    {"email": email},
                    {
                        "$set": {
                            "password": hashed_password,
                            "updated_at": datetime.utcnow()
                        }
                    }
                )
                print(f"   ✅ Password updated for user: {email}")
        except EOFError:
            print("\n   ℹ️  Skipping password update (non-interactive mode)")

        return str(existing_user["_id"])

    # Create new user
    hashed_password = hash_password(password)

    user_doc = {
        "email": email,
        "username": username,
        "password": hashed_password,
        "full_name": full_name,
        "is_active": True,
        "is_superuser": True,
        "is_verified": True,
        "email_verified": True,
        "role": "supersuperadmin",  # Legacy field
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "last_login": None
    }

    result = await users_collection.insert_one(user_doc)
    user_id = str(result.inserted_id)

    print(f"   ✅ Created user: {email}")
    print(f"   User ID: {user_id}")
    print(f"   Username: {username}")
    print(f"   Full Name: {full_name}")

    return user_id


async def assign_superadmin_role(db, user_id: str, role_name: str):
    """Assign superadmin role to user."""
    print("\n🔐 Assigning superadmin role to user...")

    user_roles_collection = db.user_roles

    # Check if role assignment already exists
    existing_assignment = await user_roles_collection.find_one({
        "user_id": user_id,
        "role_id": role_name
    })

    if existing_assignment:
        print(f"   ⚠️  User already has superadmin role assigned")
        print(f"   Assignment ID: {existing_assignment['_id']}")

        # Update to ensure it's active
        await user_roles_collection.update_one(
            {"_id": existing_assignment["_id"]},
            {
                "$set": {
                    "is_active": True,
                    "updated_at": datetime.utcnow()
                }
            }
        )
        print(f"   ✅ Ensured role assignment is active")
        return str(existing_assignment["_id"])

    # Create role assignment
    role_assignment = {
        "user_id": user_id,
        "role_id": role_name,
        "branch_id": None,  # Superadmin is not branch-specific
        "granted_by": user_id,  # Self-granted for initial setup
        "granted_at": datetime.utcnow(),
        "expires_at": None,  # Never expires
        "is_active": True,
        "context": {
            "created_by_script": True,
            "script_name": "create_supersuperadmin_rbac.py"
        }
    }

    result = await user_roles_collection.insert_one(role_assignment)
    print(f"   ✅ Assigned superadmin role to user")
    print(f"   Assignment ID: {result.inserted_id}")

    return str(result.inserted_id)


async def invalidate_permission_cache(db, user_id: str):
    """Invalidate any existing permission cache for the user."""
    print("\n🔄 Invalidating permission cache...")

    cache_collection = db.permission_cache

    result = await cache_collection.delete_many({"user_id": user_id})

    if result.deleted_count > 0:
        print(f"   ✅ Deleted {result.deleted_count} cache entries")
    else:
        print(f"   ℹ️  No cache entries to delete")


async def print_summary(db, user_id: str, email: str):
    """Print summary of the created account."""
    print("\n" + "="*70)
    print("📊 SUPERSUPERADMIN ACCOUNT SUMMARY")
    print("="*70)

    from bson import ObjectId

    users_collection = db.users
    user_roles_collection = db.user_roles
    roles_collection = db.roles

    # Get user info - convert user_id to ObjectId if it's a string
    try:
        user_oid = ObjectId(user_id) if isinstance(user_id, str) else user_id
    except:
        user_oid = user_id

    user = await users_collection.find_one({"_id": user_oid})

    # Get role assignments
    role_assignments = await user_roles_collection.find({"user_id": user_id}).to_list(None)

    print(f"\n👤 User Information:")
    print(f"   Email: {email}")
    print(f"   Username: {user.get('username', 'N/A')}")
    print(f"   Full Name: {user.get('full_name', 'N/A')}")
    print(f"   User ID: {user_id}")
    print(f"   Is Superuser: {user.get('is_superuser', False)}")
    print(f"   Is Verified: {user.get('is_verified', False)}")
    print(f"   Is Active: {user.get('is_active', False)}")

    print(f"\n🔐 Role Assignments: {len(role_assignments)}")
    for assignment in role_assignments:
        role = await roles_collection.find_one({"name": assignment["role_id"]})
        if role:
            perm_count = len(role.get("permissions", []))
            print(f"   • {role['display_name']} ({assignment['role_id']})")
            print(f"     - Permissions: {perm_count}")
            print(f"     - Priority: {role.get('priority', 0)}")
            print(f"     - Branch Specific: {role.get('branch_specific', False)}")

    print("\n" + "="*70)
    print("✨ SUPERSUPERADMIN ACCOUNT CREATED SUCCESSFULLY!")
    print("="*70)
    print(f"\n🔑 Login Credentials:")
    print(f"   Email: {email}")
    print(f"   Password: [as provided]")
    print(f"\n⚠️  IMPORTANT: Store these credentials securely!")
    print(f"\n🔐 This user can now:")
    print(f"   • Access all system features across all branches")
    print(f"   • Manage all users, roles, and permissions")
    print(f"   • Configure system settings")
    print(f"   • Create and manage backups")
    print(f"   • View all reports and analytics")
    print(f"   • Full CRUD operations on all resources")
    print("="*70)


async def main(email: str = None, password: str = None, username: str = None, full_name: str = None):
    """Main execution function."""
    print("\n")
    print("="*70)
    print("🚀 CREATING SUPERSUPERADMIN ACCOUNT WITH FULL RBAC PERMISSIONS")
    print("="*70)
    print(f"📅 Started at: {datetime.utcnow().isoformat()}")

    # Get credentials from user if not provided
    if not email:
        try:
            email = input("\nEnter email address (default: superadmin@school.com): ").strip()
            if not email:
                email = "superadmin@school.com"
        except EOFError:
            email = "superadmin@school.com"
            print(f"\nUsing default email: {email}")

    if not password:
        try:
            import getpass
            password = getpass.getpass("\nEnter password (default: SuperAdmin@123): ").strip()
            if not password:
                password = "SuperAdmin@123"
        except (EOFError, Exception):
            password = "SuperAdmin@123"
            print("\nUsing default password")

    if not username:
        try:
            username = input("\nEnter username (default: superadmin): ").strip()
            if not username:
                username = "superadmin"
        except EOFError:
            username = "superadmin"
            print(f"\nUsing default username: {username}")

    if not full_name:
        try:
            full_name = input("\nEnter full name (default: Super Administrator): ").strip()
            if not full_name:
                full_name = "Super Administrator"
        except EOFError:
            full_name = "Super Administrator"
            print(f"\nUsing default full name: {full_name}")

    print(f"\n📧 Email: {email}")
    print(f"👤 Username: {username}")
    print(f"📝 Full Name: {full_name}")

    # Connect to MongoDB
    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    try:
        # Step 1: Ensure superadmin role exists
        role_name = await ensure_superadmin_role_exists(db)

        # Step 2: Create user account
        user_id = await create_supersuperadmin_user(db, email, password, username, full_name)

        # Step 3: Assign superadmin role
        assignment_id = await assign_superadmin_role(db, user_id, role_name)

        # Step 4: Invalidate permission cache
        await invalidate_permission_cache(db, user_id)

        # Step 5: Print summary
        await print_summary(db, user_id, email)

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
    parser = argparse.ArgumentParser(description="Create a supersuperadmin account with full RBAC permissions")
    parser.add_argument("--email", help="Email address for the admin account")
    parser.add_argument("--password", help="Password for the admin account")
    parser.add_argument("--username", help="Username for the admin account")
    parser.add_argument("--full-name", help="Full name for the admin account")

    args = parser.parse_args()

    success = asyncio.run(main(
        email=args.email,
        password=args.password,
        username=args.username,
        full_name=args.full_name
    ))

    sys.exit(0 if success else 1)
