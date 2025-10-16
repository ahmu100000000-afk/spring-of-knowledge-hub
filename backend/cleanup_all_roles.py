#!/usr/bin/env python3
"""Clean up ALL duplicate and legacy role assignments"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
import os

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"

async def cleanup():
    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]
    
    # Both collections that might have role assignments
    user_role_assignments = db.user_role_assignments
    user_roles = db.user_roles
    cache = db.permission_cache
    roles_collection = db.roles
    
    print("🧹 Cleaning up ALL role assignments...")
    
    # 1. Clean user_role_assignments (the main one)
    print("\n📁 Cleaning user_role_assignments collection...")
    user_ids = await user_role_assignments.distinct("user_id")
    
    for user_id in user_ids:
        # Delete all roles that don't reference 'superadmin' by name
        deleted = await user_role_assignments.delete_many({
            "user_id": user_id,
            "role_id": {"$nin": ["superadmin"]}  # Keep only superadmin role
        })
        
        if deleted.deleted_count > 0:
            print(f"  Deleted {deleted.deleted_count} non-superadmin roles for user {user_id}")
        
        # Check for duplicate superadmin assignments
        superadmin_roles = await user_role_assignments.find({
            "user_id": user_id,
            "role_id": "superadmin"
        }).to_list(None)
        
        if len(superadmin_roles) > 1:
            print(f"  Found {len(superadmin_roles)} duplicate superadmin roles for user {user_id}")
            # Keep only the most recent one
            superadmin_roles.sort(key=lambda x: x.get('granted_at', x.get('_id')), reverse=True)
            for role in superadmin_roles[1:]:
                await user_role_assignments.delete_one({"_id": role["_id"]})
            print(f"  Kept 1, deleted {len(superadmin_roles) - 1} duplicates")
    
    # 2. Delete the entire user_roles collection (legacy)
    print("\n📁 Cleaning user_roles collection (legacy)...")
    deleted = await user_roles.delete_many({})
    print(f"  Deleted {deleted.deleted_count} legacy role assignments")
    
    # 3. Clear all permission caches
    print("\n🔄 Clearing permission cache...")
    deleted = await cache.delete_many({})
    print(f"  Cleared {deleted.deleted_count} cache entries")
    
    # 4. Summary
    print("\n📊 Final state:")
    user_role_assignments_count = await user_role_assignments.count_documents({})
    user_roles_count = await user_roles.count_documents({})
    print(f"  user_role_assignments: {user_role_assignments_count} documents")
    print(f"  user_roles: {user_roles_count} documents (should be 0)")
    
    print("\n✅ Cleanup complete!")
    client.close()

if __name__ == "__main__":
    asyncio.run(cleanup())
