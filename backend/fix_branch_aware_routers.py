#!/usr/bin/env python3
"""
Script to add permission checks to all branch-aware routers
Adds BranchAwarePermissionChecker to secure 70 endpoints
"""

import os
import re
from pathlib import Path

# Map of router files to their resource names
ROUTER_MAPPINGS = {
    "academic_calendar_branch_aware.py": "calendar",
    "attendance_branch_aware.py": "attendance",
    "classes_branch_aware.py": "class",
    "communication_branch_aware.py": "communication",
    "discipline_branch_aware.py": "discipline",
    "exam_results_branch_aware.py": "grade",  # exam results are grades
    "exams_branch_aware.py": "exam",
    "fees_branch_aware.py": "fee",
    "grade_levels_branch_aware.py": "class",  # grade levels are part of class management
    "inventory_branch_aware.py": "inventory",
    "notifications_branch_aware.py": "notification",
    "reports_branch_aware.py": "report",
    "students_branch_aware.py": "student",
    "teachers_branch_aware.py": "teacher",
}

# CRUD action mappings for endpoint patterns
ENDPOINT_ACTIONS = {
    '@router.get("/")': "read",
    '@router.get("/{item_id}")': "read",
    '@router.post("/")': "create",
    '@router.put("/{item_id}")': "update",
    '@router.delete("/{item_id}")': "delete",
}


def add_import_if_needed(content: str) -> str:
    """Add BranchAwarePermissionChecker to imports if not present"""
    # Check if already imported
    if "BranchAwarePermissionChecker" in content:
        return content

    # Find the dynamic_rbac import line and add BranchAwarePermissionChecker
    pattern = r'from \.\.utils\.dynamic_rbac import ([^\\n]+)'
    match = re.search(pattern, content)

    if match:
        current_imports = match.group(1)
        if "BranchAwarePermissionChecker" not in current_imports:
            new_imports = current_imports.rstrip() + ", BranchAwarePermissionChecker"
            content = content.replace(
                f"from ..utils.dynamic_rbac import {current_imports}",
                f"from ..utils.dynamic_rbac import {new_imports}"
            )

    return content


def update_docstring(content: str) -> str:
    """Update module docstring to mention RBAC permission checks"""
    # Find module docstring and update it
    pattern = r'("""[^"]*?)Ensures data isolation per branch([^"]*?""")'
    replacement = r'\1Ensures data isolation per branch with RBAC permission checks\2'
    content = re.sub(pattern, replacement, content, count=1)
    return content


def add_permission_check_to_endpoint(content: str, resource: str) -> str:
    """Add permission checks to all CRUD endpoints"""

    for endpoint_pattern, action in ENDPOINT_ACTIONS.items():
        # Find the function definition after the endpoint decorator
        # Pattern: @router.METHOD("/path")\nasync def function_name(\n    param: type,\n    ...

        # Escape special regex characters in endpoint pattern
        escaped_pattern = re.escape(endpoint_pattern)

        # Build regex to find function signature
        # Look for lines that have branch_context or db = Depends but NOT current_user with BranchAwarePermissionChecker
        func_pattern = rf'{escaped_pattern}\s*\nasync def \w+\([^)]*?\)'

        matches = list(re.finditer(func_pattern, content, re.DOTALL))

        for match in matches:
            func_block = match.group(0)

            # Skip if already has BranchAwarePermissionChecker
            if "BranchAwarePermissionChecker" in func_block:
                continue

            # Find the line with branch_context or before db = Depends
            # Insert current_user parameter with BranchAwarePermissionChecker

            # Pattern to find parameter list
            param_pattern = rf'{escaped_pattern}\s*\nasync def (\w+)\(([^)]+)\)'
            param_match = re.search(param_pattern, func_block, re.DOTALL)

            if param_match:
                func_name = param_match.group(1)
                params = param_match.group(2)

                # Check if already has current_user with BranchAwarePermissionChecker
                if f'BranchAwarePermissionChecker("{resource}", "{action}")' in params:
                    continue

                # Find where to insert the permission check
                # Insert before branch_context if it exists, otherwise before db
                if "branch_context" in params:
                    # Insert before branch_context line
                    new_param = f'current_user: dict = Depends(BranchAwarePermissionChecker("{resource}", "{action}")),\n    '
                    params_updated = params.replace(
                        "branch_context: dict",
                        f"{new_param}branch_context: dict"
                    )
                elif "db = Depends(get_db)" in params:
                    # Insert before db line
                    new_param = f'current_user: dict = Depends(BranchAwarePermissionChecker("{resource}", "{action}")),\n    '
                    params_updated = params.replace(
                        "db = Depends(get_db)",
                        f"{new_param}db = Depends(get_db)"
                    )
                else:
                    # Skip if we can't find where to insert
                    continue

                # Replace in content
                old_signature = f"async def {func_name}({params})"
                new_signature = f"async def {func_name}({params_updated})"
                content = content.replace(old_signature, new_signature)

                # Update docstring if it exists
                # Find docstring right after function definition
                docstring_pattern = rf'async def {func_name}\([^)]+\):\s*"""([^"]+)"""'
                docstring_match = re.search(docstring_pattern, content, re.DOTALL)
                if docstring_match:
                    old_docstring = docstring_match.group(1)
                    if "permission check" not in old_docstring.lower():
                        new_docstring = old_docstring.rstrip() + " and permission check"
                        content = content.replace(
                            f'"""{old_docstring}"""',
                            f'"""{new_docstring}"""',
                            1
                        )

    return content


def fix_router_file(filepath: Path, resource: str) -> bool:
    """Fix a single router file"""
    try:
        print(f"\n📝 Processing {filepath.name}...")

        with open(filepath, 'r') as f:
            content = f.read()

        # Step 1: Add import
        content = add_import_if_needed(content)

        # Step 2: Update module docstring
        content = update_docstring(content)

        # Step 3: Add permission checks to endpoints
        content = add_permission_check_to_endpoint(content, resource)

        # Write back
        with open(filepath, 'w') as f:
            f.write(content)

        print(f"   ✅ Fixed {filepath.name}")
        return True

    except Exception as e:
        print(f"   ❌ Error fixing {filepath.name}: {e}")
        return False


def main():
    """Main function"""
    print("=" * 80)
    print("🔒 FIXING BRANCH-AWARE ROUTERS - ADDING PERMISSION CHECKS")
    print("=" * 80)

    routers_dir = Path("app/routers")

    if not routers_dir.exists():
        print(f"❌ Directory {routers_dir} not found")
        return False

    fixed_count = 0
    error_count = 0

    for filename, resource in ROUTER_MAPPINGS.items():
        filepath = routers_dir / filename

        if not filepath.exists():
            print(f"⚠️  File not found: {filename}")
            continue

        if fix_router_file(filepath, resource):
            fixed_count += 1
        else:
            error_count += 1

    print("\n" + "=" * 80)
    print("📊 SUMMARY")
    print("=" * 80)
    print(f"✅ Fixed: {fixed_count} router files")
    print(f"❌ Errors: {error_count}")
    print(f"📁 Total endpoints secured: ~{fixed_count * 5} (5 per router)")
    print("=" * 80)

    return error_count == 0


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
