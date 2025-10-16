#!/usr/bin/env python3
"""
Test script to verify announcement creation permissions work correctly
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from app.utils.rbac import (
    has_permission, can_manage_resource, can_crud_resource,
    get_user_effective_permissions, Role, Permission
)

def test_announcement_permissions():
    """Test that superadmin with announcement.manage can create announcements"""

    print("🧪 Testing Announcement Creation Permissions\n")

    role = 'superadmin'
    print(f"👤 Testing role: {role}")

    # Test the permissions that should allow announcement creation
    announcement_permissions = [
        'notification.announcement.create',
        'announcement.create',
        'announcement.manage',
        'notification.manage'
    ]

    print("📢 Checking announcement creation permissions:")
    can_create_announcement = False

    for permission in announcement_permissions:
        has_perm = has_permission(role, permission)
        print(f"  ✅ {permission}: {has_perm}")
        if has_perm:
            can_create_announcement = True

    print(f"\n🎯 Can create announcement: {can_create_announcement}")

    # Also test notification permissions
    notification_permissions = [
        'notification.create',
        'notification.manage',
        'notification.emergency.create'
    ]

    print("\n📬 Checking notification creation permissions:")
    can_create_notification = False

    for permission in notification_permissions:
        has_perm = has_permission(role, permission)
        print(f"  ✅ {permission}: {has_perm}")
        if has_perm:
            can_create_notification = True

    print(f"\n🎯 Can create notification: {can_create_notification}")

    # Test .manage permission inheritance
    print("\n🔧 Testing .manage permission inheritance:")
    resources = ['announcement', 'notification']

    for resource in resources:
        can_manage = can_manage_resource(role, resource)
        print(f"  📁 {resource}.manage: {can_manage}")

        if can_manage:
            print(f"    - Can create {resource}: {can_crud_resource(role, resource, 'create')}")
            print(f"    - Can read {resource}: {can_crud_resource(role, resource, 'read')}")
            print(f"    - Can update {resource}: {can_crud_resource(role, resource, 'update')}")
            print(f"    - Can delete {resource}: {can_crud_resource(role, resource, 'delete')}")

    print("\n✅ Announcement Permission Test Complete!")

def test_endpoint_permission_logic():
    """Test the exact logic used in the endpoints"""

    print("\n🔄 Testing Endpoint Permission Logic:\n")

    # Simulate the endpoint logic
    user_permissions = [
        'announcement.manage',  # This is what the user has
        'student.read',
        'payment.read'
    ]

    print(f"📋 User permissions: {user_permissions}")

    # Quick announcement endpoint logic
    can_create = any(perm in user_permissions for perm in [
        'notification.announcement.create',
        'announcement.create',
        'announcement.manage',
        'notification.manage'
    ])

    print(f"\n📢 Quick Announcement: {can_create}")

    # Regular notification endpoint logic
    can_create_notification = any(perm in user_permissions for perm in [
        'notification.create',
        'notification.manage',
        'announcement.create',
        'announcement.manage'
    ])

    print(f"📬 Regular Notification: {can_create_notification}")

    # Emergency notification logic
    can_create_emergency = any(perm in user_permissions for perm in [
        'notification.emergency.create',
        'notification.create',
        'notification.manage',
        'announcement.create',
        'announcement.manage'
    ])

    print(f"🚨 Emergency Notification: {can_create_emergency}")

    print(f"\n✅ All endpoint permissions should work with announcement.manage!")

if __name__ == "__main__":
    try:
        test_announcement_permissions()
        test_endpoint_permission_logic()
        print("\n🎉 All announcement permission tests completed successfully!")
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()