#!/usr/bin/env python3
"""
Fix User Branch ID Synchronization

This script synchronizes user branch_id fields with their role assignments.
When a user has a branch-specific role, their branch_id should be set in the users collection.
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "spring_of_knowledge")


async def main():
    print("=" * 80)
    print("User Branch ID Synchronization Script")
    print("=" * 80)

    client = AsyncIOMotorClient(MONGO_URI)
    db = client[DATABASE_NAME]

    users_collection = db["users"]
    roles_collection = db["roles"]
    user_role_assignments_collection = db["user_role_assignments"]

    print("\n📊 Current State:")
    total_users = await users_collection.count_documents({})
    users_with_branch = await users_collection.count_documents({"branch_id": {"$ne": None, "$ne": ""}})
    print(f"   - Total Users: {total_users}")
    print(f"   - Users with branch_id: {users_with_branch}")

    print("\n🔍 Finding users with branch-specific roles...")

    # Get all branch-specific roles
    branch_specific_roles = await roles_collection.find({"branch_specific": True, "is_active": True}).to_list(None)
    branch_role_ids = [str(role["_id"]) for role in branch_specific_roles]

    print(f"   - Found {len(branch_specific_roles)} branch-specific roles")
    for role in branch_specific_roles:
        print(f"     • {role.get('display_name', role['name'])}")

    # Find all role assignments with branch-specific roles
    assignments = await user_role_assignments_collection.find({
        "role_id": {"$in": branch_role_ids},
        "is_active": True,
        "branch_id": {"$ne": None, "$ne": ""}
    }).to_list(None)

    print(f"\n   - Found {len(assignments)} active branch-specific role assignments")

    # Group assignments by user_id
    user_branch_map = {}
    for assignment in assignments:
        user_id = assignment["user_id"]
        branch_id = assignment.get("branch_id")

        if branch_id:
            # If user has multiple branch assignments, keep track of the first one
            if user_id not in user_branch_map:
                user_branch_map[user_id] = branch_id

    print(f"   - {len(user_branch_map)} users need branch_id synchronization")

    if not user_branch_map:
        print("\n✅ All users are already synchronized!")
        client.close()
        return

    print("\n🔧 Synchronizing user branch_id fields...")

    updated_count = 0
    already_correct = 0

    for user_id, branch_id in user_branch_map.items():
        # Check current user branch_id
        user = await users_collection.find_one({"_id": user_id})

        if not user:
            print(f"   ⚠️  User {user_id} not found, skipping...")
            continue

        current_branch_id = user.get("branch_id")

        # Only update if branch_id is missing or empty
        if current_branch_id is None or current_branch_id == "":
            result = await users_collection.update_one(
                {"_id": user_id},
                {
                    "$set": {
                        "branch_id": branch_id,
                        "updated_at": datetime.utcnow()
                    }
                }
            )

            if result.modified_count > 0:
                user_email = user.get("email", "unknown")
                print(f"   ✅ Updated {user_email}: branch_id = {branch_id}")
                updated_count += 1
        else:
            already_correct += 1

    print(f"\n📊 Synchronization Results:")
    print(f"   - Updated: {updated_count} users")
    print(f"   - Already correct: {already_correct} users")
    print(f"   - Total processed: {len(user_branch_map)} users")

    # Verify final state
    print("\n✅ Final Verification:")
    users_with_branch_after = await users_collection.count_documents({"branch_id": {"$ne": None, "$ne": ""}})
    print(f"   - Users with branch_id: {users_with_branch_after}")
    print(f"   - Increase: +{users_with_branch_after - users_with_branch}")

    print("\n" + "=" * 80)
    print("✅ Synchronization Complete!")
    print("=" * 80)

    print("\n📌 Note: This script only syncs existing role assignments.")
    print("   For future role assignments, the backend endpoint should be updated")
    print("   to automatically set user.branch_id when assigning branch-specific roles.")

    client.close()


if __name__ == "__main__":
    asyncio.run(main())
