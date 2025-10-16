#!/usr/bin/env python3
"""Clean up duplicate role assignments and ensure only superadmin role exists"""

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
    
    user_roles = db.user_roles
    cache = db.permission_cache
    
    print("🧹 Cleaning up duplicate role assignments...")
    
    # Get all user_ids
    user_ids = await user_roles.distinct("user_id")
    
    for user_id in user_ids:
        # Delete all non-superadmin roles
        result = await user_roles.delete_many({
            "user_id": user_id,
            "role_id": {"$ne": "superadmin"}
        })
        
        if result.deleted_count > 0:
            print(f"  Deleted {result.deleted_count} non-superadmin roles for user {user_id}")
        
        # Check for duplicate superadmin assignments
        superadmin_roles = await user_roles.find({
            "user_id": user_id,
            "role_id": "superadmin"
        }).to_list(None)
        
        if len(superadmin_roles) > 1:
            print(f"  Found {len(superadmin_roles)} duplicate superadmin roles for user {user_id}")
            # Keep only the first one
            for role in superadmin_roles[1:]:
                await user_roles.delete_one({"_id": role["_id"]})
            print(f"  Kept 1, deleted {len(superadmin_roles) - 1} duplicates")
    
    # Clear all permission caches
    deleted = await cache.delete_many({})
    print(f"\n🔄 Cleared {deleted.deleted_count} permission cache entries")
    
    print("\n✅ Cleanup complete!")
    client.close()

if __name__ == "__main__":
    asyncio.run(cleanup())
