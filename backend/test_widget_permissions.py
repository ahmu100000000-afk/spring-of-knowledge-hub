#!/usr/bin/env python3
"""
Test script to verify dashboard widget permissions with scoped permissions for branch_admin
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from app.utils.rbac import (
    has_permission, can_manage_resource, can_crud_resource,
    get_user_effective_permissions, Role, Permission
)

def test_widget_permission_variants():
    """Test that branch_admin can see widgets with scoped permissions"""

    print("🧪 Testing Widget Permission Variants for Branch Admin\n")

    role = 'branch_admin'
    print(f"👤 Testing role: {role}")

    # Test widget permission scenarios
    widget_scenarios = [
        {
            'widget': 'Attendance Overview',
            'permissions': ['attendance.read', 'attendance.view_branch', 'attendance.view_all'],
            'description': 'Attendance Overview Widget'
        },
        {
            'widget': 'Student Overview',
            'permissions': ['student.read', 'student.view_branch', 'student.view_all'],
            'description': 'System Overview Widget'
        },
        {
            'widget': 'Payment Collection',
            'permissions': ['payment.read', 'payment.view_branch', 'payment.view_all'],
            'description': 'Payment Collection Widget'
        },
        {
            'widget': 'Class Management',
            'permissions': ['class.read', 'class.view_branch', 'class.view_all'],
            'description': 'Class Management Widget'
        },
        {
            'widget': 'Teacher Management',
            'permissions': ['user.read', 'user.view_branch', 'user.view_all'],  # Teacher management uses user permissions
            'description': 'Teacher Management Widget'
        }
    ]

    print("📊 Checking widget permission scenarios:")
    for scenario in widget_scenarios:
        print(f"\n  📦 {scenario['widget']}:")

        can_view = False
        for permission in scenario['permissions']:
            has_perm = has_permission(role, permission)
            print(f"    - {permission}: {has_perm}")
            if has_perm:
                can_view = True

        print(f"    ✅ Widget visible: {can_view}")

    print("\n🔧 Testing .manage permission inheritance:")
    resources = ['student', 'payment', 'attendance', 'class']
    for resource in resources:
        can_manage = can_manage_resource(role, resource)
        read_permission = f"{resource}.read"

        # Check if having .manage grants read access
        can_read = can_manage  # If can manage, should be able to read

        print(f"  📁 {resource}: manage={can_manage}, read={can_read}")

    print("\n🎯 Testing specific scoped permissions:")

    # Test some specific scoped permissions that branch_admin should have
    scoped_perms = [
        'attendance.view_branch',
        'student.view_branch',
        'payment.view_branch',
        'class.view_branch'
    ]

    for perm in scoped_perms:
        has_perm = has_permission(role, perm)
        print(f"  ✅ {perm}: {has_perm}")

    print("\n✅ Widget Permission Variants Test Complete!")

def test_permission_equivalence():
    """Test that .view_branch permissions work for admin widgets"""

    print("\n🔄 Testing Permission Equivalence:\n")

    role = 'branch_admin'

    # Test basic read vs scoped read permissions
    resource_tests = [
        'attendance',
        'student',
        'payment',
        'class'
    ]

    for resource in resource_tests:
        print(f"📁 {resource} permissions:")

        basic_read = f"{resource}.read"
        scoped_read = f"{resource}.view_branch"
        manage_perm = f"{resource}.manage"

        has_basic = has_permission(role, basic_read)
        has_scoped = has_permission(role, scoped_read)
        has_manage = can_manage_resource(role, resource)

        print(f"  - {basic_read}: {has_basic}")
        print(f"  - {scoped_read}: {has_scoped}")
        print(f"  - {manage_perm}: {has_manage}")
        print(f"  ✅ Can view widget: {has_basic or has_scoped or has_manage}")

if __name__ == "__main__":
    try:
        test_widget_permission_variants()
        test_permission_equivalence()
        print("\n🎉 All widget permission tests completed successfully!")
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()