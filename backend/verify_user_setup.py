#!/usr/bin/env python3
"""Verify user setup and show what permissions they will get"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
import os

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"

async def verify(user_email):
    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]
    
    users = db.users
    roles_collection = db.roles
    user_role_assignments = db.user_role_assignments
    
    print(f"\n🔍 Verifying setup for: {user_email}\n")
    
    # Find user
    user = await users.find_one({"email": user_email})
    if not user:
        print(f"❌ User not found")
        return
    
    user_id = str(user["_id"])
    print(f"✅ User found: {user_id}")
    print(f"   Email: {user.get('email')}")
    print(f"   Full Name: {user.get('full_name')}")
    print(f"   Role field: {user.get('role')}")
    
    # Find role assignments
    print(f"\n📋 Role Assignments:")
    assignments = await user_role_assignments.find({"user_id": user_id}).to_list(None)
    
    if not assignments:
        print(f"   ❌ No role assignments found!")
        return
    
    all_permissions = set()
    for assignment in assignments:
        role_id = assignment.get("role_id")
        print(f"\n   Role ID: {role_id}")
        
        # Get role details
        role = await roles_collection.find_one({"name": role_id})
        if role:
            print(f"   Display Name: {role.get('display_name')}")
            print(f"   Permissions: {len(role.get('permissions', []))}")
            all_permissions.update(role.get('permissions', []))
            
            # Show first 10 permissions as sample
            sample_perms = list(role.get('permissions', []))[:10]
            print(f"   Sample permissions:")
            for perm in sample_perms:
                print(f"      • {perm}")
        else:
            print(f"   ❌ Role not found in roles collection!")
    
    print(f"\n📊 Summary:")
    print(f"   Total unique permissions: {len(all_permissions)}")
    
    # Check for specific permissions
    important_perms = ['message.read', 'message.create', 'message.send', 'message.manage']
    print(f"\n🔑 Checking important permissions:")
    for perm in important_perms:
        has_it = perm in all_permissions
        status = "✅" if has_it else "❌"
        print(f"   {status} {perm}")
    
    client.close()

if __name__ == "__main__":
    asyncio.run(verify("superadmin@springofknowledge.edu"))
