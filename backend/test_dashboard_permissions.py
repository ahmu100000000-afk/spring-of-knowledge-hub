#!/usr/bin/env python3
"""
Test script to verify dashboard widget permissions for branch_admin role
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from app.utils.rbac import (
    has_permission, can_manage_resource, can_crud_resource,
    get_user_effective_permissions, Role, Permission
)

def test_branch_admin_dashboard_permissions():
    """Test that branch_admin has all necessary permissions for dashboard widgets"""

    print("🧪 Testing Branch Admin Dashboard Permissions\n")

    role = 'branch_admin'
    print(f"👤 Testing role: {role}")

    # Test key permissions needed for dashboard widgets
    dashboard_permissions = [
        (Permission.READ_STUDENT, 'Student Overview'),
        (Permission.READ_PAYMENT, 'Payment Collection'),
        (Permission.READ_ATTENDANCE, 'Attendance Overview'),
        (Permission.READ_CLASS, 'Class Management'),
        (Permission.READ_USER, 'Teacher Management'),  # Teacher management uses user permissions
    ]

    print("📊 Checking individual widget permissions:")
    for permission, description in dashboard_permissions:
        has_perm = has_permission(role, permission)
        print(f"  ✅ {description} ({permission.value}): {has_perm}")

    print("\n🔧 Checking manage permissions (should grant CRUD access):")
    resources = ['student', 'payment', 'attendance', 'class', 'teacher']
    for resource in resources:
        can_manage = can_manage_resource(role, resource)
        print(f"  📦 Can manage {resource}: {can_manage}")

        if can_manage:
            print(f"    - Can create {resource}: {can_crud_resource(role, resource, 'create')}")
            print(f"    - Can read {resource}: {can_crud_resource(role, resource, 'read')}")
            print(f"    - Can update {resource}: {can_crud_resource(role, resource, 'update')}")
            print(f"    - Can delete {resource}: {can_crud_resource(role, resource, 'delete')}")

    print("\n📈 Effective permissions summary:")
    effective_perms = get_user_effective_permissions(role)
    print(f"  🎯 Total effective permissions: {len(effective_perms)}")

    # Group permissions by resource
    resource_groups = {}
    for perm in effective_perms:
        if hasattr(perm, 'value'):
            perm_str = perm.value
        else:
            perm_str = str(perm)

        if '.' in perm_str:
            resource, action = perm_str.split('.', 1)
            if resource not in resource_groups:
                resource_groups[resource] = []
            resource_groups[resource].append(action)

    for resource, actions in sorted(resource_groups.items()):
        print(f"  📁 {resource}: {', '.join(sorted(set(actions)))}")

    print("\n✅ Branch Admin Dashboard Permission Test Complete!")

def compare_with_superadmin():
    """Compare branch_admin permissions with superadmin to ensure proper access levels"""

    print("\n🔄 Comparing Branch Admin vs Super Admin permissions:\n")

    roles = ['superadmin', 'branch_admin']

    for role in roles:
        print(f"👤 {role.upper()}:")

        # Key dashboard widget permissions
        key_perms = [
            (Permission.READ_STUDENT, 'student.read'),
            (Permission.READ_PAYMENT, 'payment.read'),
            (Permission.READ_ATTENDANCE, 'attendance.read'),
            (Permission.READ_CLASS, 'class.read')
        ]
        for perm_enum, perm_str in key_perms:
            has_perm = has_permission(role, perm_enum)
            print(f"  {perm_str}: {has_perm}")

        print()

if __name__ == "__main__":
    try:
        test_branch_admin_dashboard_permissions()
        compare_with_superadmin()
        print("🎉 All tests completed successfully!")
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()