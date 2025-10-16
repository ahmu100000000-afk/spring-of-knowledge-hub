#!/usr/bin/env python3
"""
Add announcement.manage permission to branch_admin role.
"""

from pymongo import MongoClient
import os
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

client = MongoClient(os.getenv('MONGODB_URI', 'mongodb://localhost:27017/'))
db = client['spring_of_knowledge']

def main():
    print("=" * 60)
    print("Adding announcement.manage to branch_admin role")
    print("=" * 60)
    print()

    # Get the branch_admin role
    role = db.roles.find_one({'name': 'branch_admin'})
    if not role:
        print("❌ branch_admin role not found!")
        return

    print(f"Current permissions: {len(role.get('permissions', []))}")

    # Check if announcement.manage already exists
    current_perms = set(role.get('permissions', []))

    if 'announcement.manage' in current_perms:
        print("✓ announcement.manage already in role")
        return

    # Add the permission
    new_perms = list(current_perms)
    new_perms.append('announcement.manage')

    # Update the role
    result = db.roles.update_one(
        {'name': 'branch_admin'},
        {
            '$set': {
                'permissions': new_perms,
                'updated_at': datetime.utcnow()
            }
        }
    )

    if result.modified_count > 0:
        print(f"✅ Added announcement.manage to branch_admin role")
        print(f"New permission count: {len(new_perms)}")
        print()
        print("The permission expansion happens automatically in the backend,")
        print("so users with announcement.manage will have access to:")
        print("  - announcement.create")
        print("  - announcement.read")
        print("  - announcement.update")
        print("  - announcement.delete")
        print("  - announcement.analytics.view")
        print("  - announcement.template.view")
        print("  - announcement.template.create")
        print("  - announcement.template.update")
        print("  - announcement.template.delete")
        print("  - ... and 17 more announcement permissions")
    else:
        print("⚠️ No changes made")

if __name__ == '__main__':
    main()
