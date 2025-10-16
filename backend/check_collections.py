#!/usr/bin/env python3
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
import os

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"

async def check():
    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]
    
    collections = await db.list_collection_names()
    print("📋 Collections in database:")
    for col in sorted(collections):
        if 'role' in col.lower() or 'permission' in col.lower():
            count = await db[col].count_documents({})
            print(f"  • {col}: {count} documents")
    
    print("\n🔍 Checking user role assignments:")
    
    # Check user_roles collection
    user_roles_count = await db.user_roles.count_documents({})
    print(f"  user_roles: {user_roles_count} documents")
    if user_roles_count > 0:
        sample = await db.user_roles.find_one()
        print(f"    Sample: {sample}")
    
    # Check user_role_assignments collection
    user_role_assignments_count = await db.user_role_assignments.count_documents({})
    print(f"  user_role_assignments: {user_role_assignments_count} documents")
    if user_role_assignments_count > 0:
        sample = await db.user_role_assignments.find_one()
        print(f"    Sample: {sample}")
    
    client.close()

if __name__ == "__main__":
    asyncio.run(check())
