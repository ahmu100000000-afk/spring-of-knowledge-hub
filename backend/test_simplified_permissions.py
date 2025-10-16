#!/usr/bin/env python3
"""
Test script to verify simplified RBAC with .manage permission override
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from app.utils.rbac import (
    has_permission, can_manage_resource, can_crud_resource,
    get_user_effective_permissions, Role, Permission
)

def test_manage_permission_override():
    """Test that .manage permissions override individual CRUD permissions"""

    print("🧪 Testing simplified RBAC with .manage permission override\n")

    # Test different roles
    test_roles = [
        ('superadmin', 'SuperAdmin - should have all permissions'),
        ('super_admin', 'Super Admin - should have most permissions'),
        ('branch_admin', 'Branch Admin - should have branch-level permissions'),
        ('teacher', 'Teacher - should have limited permissions'),
        ('student', 'Student - should have minimal permissions')
    ]

    for role, description in test_roles:
        print(f"🔍 Testing {role}: {description}")

        # Test resource-specific CRUD operations
        resources = ['user', 'student', 'payment', 'attendance']

        for resource in resources:
            print(f"  📦 Resource: {resource}")

            # Test if user can manage the resource
            can_manage = can_manage_resource(role, resource)
            print(f"    ✅ Can manage {resource}: {can_manage}")

            # Test individual CRUD operations
            for action in ['create', 'read', 'update', 'delete']:
                can_crud = can_crud_resource(role, resource, action)
                print(f"      - Can {action} {resource}: {can_crud}")

        print()

    print("=" * 60)

def test_effective_permissions():
    """Test effective permissions calculation"""

    print("🔮 Testing effective permissions calculation\n")

    for role in ['superadmin', 'branch_admin', 'teacher']:
        print(f"👤 Role: {role}")

        effective_perms = get_user_effective_permissions(role)
        print(f"  📊 Total effective permissions: {len(effective_perms)}")

        # Show some example permissions
        sample_perms = list(effective_perms)[:5]
        for perm in sample_perms:
            if hasattr(perm, 'value'):
                print(f"    - {perm.value}")
            else:
                print(f"    - {perm}")

        if len(effective_perms) > 5:
            print(f"    ... and {len(effective_perms) - 5} more")

        print()

def test_permission_inheritance():
    """Test permission inheritance and precedence"""

    print("🎯 Testing permission inheritance scenarios\n")

    # Test scenario: If user has student.manage, they should be able to do all student CRUD
    role = 'branch_admin'
    print(f"👤 Testing role: {role}")

    student_manage = can_manage_resource(role, 'student')
    print(f"  📚 Can manage students: {student_manage}")

    if student_manage:
        print("  ✅ Since user can manage students, they should be able to:")
        for action in ['create', 'read', 'update', 'delete']:
            can_action = can_crud_resource(role, 'student', action)
            print(f"    - {action} student: {can_action}")

            # This should always be True if they have manage permission
            if not can_action:
                print(f"    ❌ ERROR: manage permission should grant {action} access!")

    print()

def main():
    """Run all tests"""

    print("🚀 Starting Simplified RBAC Tests\n")

    try:
        test_manage_permission_override()
        test_effective_permissions()
        test_permission_inheritance()

        print("✅ All tests completed!")

    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()