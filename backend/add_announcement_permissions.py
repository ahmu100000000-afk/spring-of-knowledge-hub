#!/usr/bin/env python3
"""
Add announcement permissions to the database.

This script adds all the necessary announcement.* permissions that mirror
the notification.* permissions, so users with announcement.manage can access
notification endpoints.
"""

from pymongo import MongoClient
import os
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

client = MongoClient(os.getenv('MONGODB_URI', 'mongodb://localhost:27017/'))
db = client['spring_of_knowledge']

# Define all announcement permissions
announcement_permissions = [
    # Basic CRUD
    {
        'name': 'announcement.create',
        'resource': 'announcement',
        'action': 'create',
        'description': 'Create new announcements and notifications',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.read',
        'resource': 'announcement',
        'action': 'read',
        'description': 'View announcements and notifications',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.update',
        'resource': 'announcement',
        'action': 'update',
        'description': 'Update existing announcements',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.delete',
        'resource': 'announcement',
        'action': 'delete',
        'description': 'Delete announcements',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.manage',
        'resource': 'announcement',
        'action': 'manage',
        'description': 'Full control over announcements (includes all announcement permissions)',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },

    # View permissions
    {
        'name': 'announcement.view',
        'resource': 'announcement',
        'action': 'view',
        'description': 'View announcements (alias for read)',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.view_all',
        'resource': 'announcement',
        'action': 'view_all',
        'description': 'View all announcements across all branches',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.view_own',
        'resource': 'announcement',
        'action': 'view_own',
        'description': 'View own announcements only',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.view_branch',
        'resource': 'announcement',
        'action': 'view_branch',
        'description': 'View announcements for own branch',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },

    # Analytics permissions
    {
        'name': 'announcement.analytics.view',
        'resource': 'announcement',
        'action': 'analytics.view',
        'description': 'View announcement analytics and statistics',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.analytics.create',
        'resource': 'announcement',
        'action': 'analytics.create',
        'description': 'Create custom analytics reports',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.analytics.manage',
        'resource': 'announcement',
        'action': 'analytics.manage',
        'description': 'Manage announcement analytics',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },

    # Template permissions
    {
        'name': 'announcement.template.view',
        'resource': 'announcement',
        'action': 'template.view',
        'description': 'View announcement templates',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.template.create',
        'resource': 'announcement',
        'action': 'template.create',
        'description': 'Create announcement templates',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.template.update',
        'resource': 'announcement',
        'action': 'template.update',
        'description': 'Update announcement templates',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.template.delete',
        'resource': 'announcement',
        'action': 'template.delete',
        'description': 'Delete announcement templates',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },

    # Scheduling permissions
    {
        'name': 'announcement.schedule.view',
        'resource': 'announcement',
        'action': 'schedule.view',
        'description': 'View scheduled announcements',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.schedule.create',
        'resource': 'announcement',
        'action': 'schedule.create',
        'description': 'Schedule announcements for future delivery',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.schedule.update',
        'resource': 'announcement',
        'action': 'schedule.update',
        'description': 'Update scheduled announcements',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.schedule.delete',
        'resource': 'announcement',
        'action': 'schedule.delete',
        'description': 'Delete scheduled announcements',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },

    # Additional actions
    {
        'name': 'announcement.send',
        'resource': 'announcement',
        'action': 'send',
        'description': 'Send announcements immediately',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.approve',
        'resource': 'announcement',
        'action': 'approve',
        'description': 'Approve announcements before sending',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.reject',
        'resource': 'announcement',
        'action': 'reject',
        'description': 'Reject announcement requests',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.export',
        'resource': 'announcement',
        'action': 'export',
        'description': 'Export announcement data',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.import',
        'resource': 'announcement',
        'action': 'import',
        'description': 'Import announcement data',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
    {
        'name': 'announcement.generate',
        'resource': 'announcement',
        'action': 'generate',
        'description': 'Generate announcements from templates',
        'is_active': True,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'context': {}
    },
]

def main():
    print("=" * 60)
    print("Adding Announcement Permissions to Database")
    print("=" * 60)
    print()

    # Check existing permissions
    existing = list(db.permissions.find({'resource': 'announcement'}))
    print(f"Current announcement permissions: {len(existing)}")

    # Insert or update permissions
    added = 0
    updated = 0
    skipped = 0

    for perm in announcement_permissions:
        existing_perm = db.permissions.find_one({'name': perm['name']})

        if existing_perm:
            # Update existing permission
            result = db.permissions.update_one(
                {'name': perm['name']},
                {'$set': {
                    'description': perm['description'],
                    'is_active': perm['is_active'],
                    'updated_at': datetime.utcnow()
                }}
            )
            if result.modified_count > 0:
                print(f"✓ Updated: {perm['name']}")
                updated += 1
            else:
                print(f"- Skipped: {perm['name']} (no changes)")
                skipped += 1
        else:
            # Insert new permission
            result = db.permissions.insert_one(perm)
            print(f"+ Added: {perm['name']}")
            added += 1

    print()
    print("=" * 60)
    print("Summary:")
    print(f"  Added: {added}")
    print(f"  Updated: {updated}")
    print(f"  Skipped: {skipped}")
    print(f"  Total announcement permissions: {len(announcement_permissions)}")
    print("=" * 60)
    print()

    # Verify
    final_count = db.permissions.count_documents({'resource': 'announcement'})
    print(f"✅ Database now has {final_count} announcement permissions")
    print()

    # Show what roles should get these permissions
    print("=" * 60)
    print("Next Steps:")
    print("=" * 60)
    print()
    print("You may want to add announcement.manage permission to roles:")
    print("  - superadmin (has all permissions)")
    print("  - hq_admin")
    print("  - branch_admin")
    print()
    print("To add to branch_admin role, run:")
    print("  python3 add_permissions_to_role.py branch_admin announcement.manage")
    print()

if __name__ == '__main__':
    main()
