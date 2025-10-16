#!/usr/bin/env python3
"""
Comprehensive Security Audit for FastAPI Routers
Identifies endpoints missing proper RBAC/permission checks
"""

import os
import re
from pathlib import Path
from typing import List, Dict, Tuple

ROUTERS_DIR = "app/routers"

# Patterns to identify endpoints
ENDPOINT_PATTERN = r'@router\.(get|post|put|delete|patch)\s*\(\s*["\']([^"\']+)["\']'

# Patterns to identify protection
PROTECTION_PATTERNS = {
    "has_permission": r"has_permission\(",
    "require_permission": r"@require_permission\(",
    "PermissionChecker": r"PermissionChecker\(",
    "AdminPermissionChecker": r"AdminPermissionChecker\(",
    "get_current_user": r"Depends\(get_current_user\)",
    "role_check": r"current_user\.get\(['\"]role['\"]\)",
    "permissions_check": r"user_permissions",
}

# Public endpoints that don't need protection
PUBLIC_ENDPOINTS = [
    "/login", "/register", "/health", "/docs", "/redoc", "/openapi.json",
    "/token", "/refresh", "/reset-password", "/verify-email"
]


def analyze_file(filepath: str) -> Dict:
    """Analyze a single router file for security issues."""
    with open(filepath, 'r') as f:
        content = f.read()

    # Find all endpoints
    endpoints = re.findall(ENDPOINT_PATTERN, content)

    results = {
        "file": filepath,
        "total_endpoints": len(endpoints),
        "protected": [],
        "unprotected": [],
        "partially_protected": [],
        "public": []
    }

    for method, path in endpoints:
        # Check if endpoint is public
        is_public = any(pub in path for pub in PUBLIC_ENDPOINTS)

        if is_public:
            results["public"].append((method.upper(), path))
            continue

        # Find the function definition for this endpoint
        pattern = rf'@router\.{method}\s*\(["\']({re.escape(path)})["\'].*?\n.*?async def ([^\(]+)'
        match = re.search(pattern, content, re.DOTALL)

        if not match:
            continue

        func_name = match.group(2).strip()

        # Find function body (approximate - get next 50 lines)
        func_start = match.end()
        func_lines = content[func_start:func_start+3000]

        # Check for protection patterns
        protection_found = []
        for prot_name, prot_pattern in PROTECTION_PATTERNS.items():
            if re.search(prot_pattern, func_lines):
                protection_found.append(prot_name)

        endpoint_info = {
            "method": method.upper(),
            "path": path,
            "function": func_name,
            "protection": protection_found
        }

        if not protection_found:
            results["unprotected"].append(endpoint_info)
        elif "get_current_user" in protection_found and len(protection_found) == 1:
            # Has auth but no permission check
            results["partially_protected"].append(endpoint_info)
        else:
            results["protected"].append(endpoint_info)

    return results


def categorize_risk(method: str, path: str, resource: str) -> str:
    """Categorize the security risk level."""
    # Critical: Write operations on sensitive data
    if method in ["POST", "PUT", "DELETE", "PATCH"]:
        if any(word in path.lower() for word in ["payment", "user", "admin", "system", "backup"]):
            return "CRITICAL"
        return "HIGH"

    # High: Read operations on sensitive data
    if any(word in path.lower() for word in ["payment", "salary", "financial", "admin", "system"]):
        return "HIGH"

    return "MEDIUM"


def suggest_permission(method: str, path: str, file: str) -> str:
    """Suggest the appropriate permission for an endpoint."""
    # Extract resource from file name
    resource = Path(file).stem.replace("_branch_aware", "").replace("_", "")

    # Map HTTP methods to actions
    action_map = {
        "GET": "read",
        "POST": "create",
        "PUT": "update",
        "DELETE": "delete",
        "PATCH": "update"
    }

    action = action_map.get(method, "read")

    # Special cases
    if "export" in path.lower():
        return f"{resource}.export"
    if "import" in path.lower():
        return f"{resource}.import"
    if "stats" in path.lower() or "dashboard" in path.lower():
        return f"{resource}.view_stats"
    if "sync" in path.lower():
        return f"{resource}.sync"

    return f"{resource}.{action}"


def generate_report():
    """Generate comprehensive security audit report."""
    print("=" * 80)
    print("COMPREHENSIVE SECURITY AUDIT REPORT")
    print("=" * 80)
    print()

    router_files = [
        f for f in Path(ROUTERS_DIR).glob("*.py")
        if f.name not in ["__init__.py"] and "backup" not in f.name and "old" not in f.name
    ]

    all_results = []
    total_endpoints = 0
    total_protected = 0
    total_unprotected = 0
    total_partial = 0

    critical_issues = []
    high_issues = []
    medium_issues = []

    for router_file in sorted(router_files):
        result = analyze_file(str(router_file))
        all_results.append(result)

        total_endpoints += result["total_endpoints"]
        total_protected += len(result["protected"])
        total_unprotected += len(result["unprotected"])
        total_partial += len(result["partially_protected"])

        # Collect issues by risk level
        for endpoint in result["unprotected"] + result["partially_protected"]:
            risk = categorize_risk(endpoint["method"], endpoint["path"], router_file.stem)
            suggested_perm = suggest_permission(endpoint["method"], endpoint["path"], str(router_file))

            issue = {
                "file": router_file.name,
                "endpoint": f"{endpoint['method']} {endpoint['path']}",
                "function": endpoint["function"],
                "risk": risk,
                "current_protection": endpoint.get("protection", []),
                "suggested_permission": suggested_perm,
                "is_partial": endpoint in result["partially_protected"]
            }

            if risk == "CRITICAL":
                critical_issues.append(issue)
            elif risk == "HIGH":
                high_issues.append(issue)
            else:
                medium_issues.append(issue)

    # Print summary
    print("📊 OVERALL SUMMARY")
    print("=" * 80)
    print(f"Total Router Files Audited: {len(router_files)}")
    print(f"Total Endpoints Found: {total_endpoints}")
    print(f"  ✅ Properly Protected: {total_protected} ({total_protected/total_endpoints*100:.1f}%)")
    print(f"  ⚠️  Partially Protected: {total_partial} ({total_partial/total_endpoints*100:.1f}%)")
    print(f"  ❌ Unprotected: {total_unprotected} ({total_unprotected/total_endpoints*100:.1f}%)")
    print()

    print("🚨 SECURITY ISSUES BY RISK LEVEL")
    print("=" * 80)
    print(f"  🔴 CRITICAL: {len(critical_issues)}")
    print(f"  🟠 HIGH: {len(high_issues)}")
    print(f"  🟡 MEDIUM: {len(medium_issues)}")
    print()

    # Print critical issues
    if critical_issues:
        print("🔴 CRITICAL ISSUES (Immediate Action Required)")
        print("=" * 80)
        for i, issue in enumerate(critical_issues[:20], 1):  # Show first 20
            status = "PARTIAL" if issue["is_partial"] else "NONE"
            print(f"\n{i}. {issue['file']} - {issue['endpoint']}")
            print(f"   Function: {issue['function']}")
            print(f"   Current Protection: {status}")
            print(f"   Recommended: Add {issue['suggested_permission']} permission check")

        if len(critical_issues) > 20:
            print(f"\n   ... and {len(critical_issues) - 20} more critical issues")
        print()

    # Print high issues
    if high_issues:
        print("🟠 HIGH PRIORITY ISSUES")
        print("=" * 80)
        for i, issue in enumerate(high_issues[:15], 1):  # Show first 15
            status = "PARTIAL" if issue["is_partial"] else "NONE"
            print(f"{i}. {issue['file']} - {issue['endpoint']}")
            print(f"   Recommended: {issue['suggested_permission']}")

        if len(high_issues) > 15:
            print(f"   ... and {len(high_issues) - 15} more high priority issues")
        print()

    # Print file-by-file summary
    print("📁 FILE-BY-FILE BREAKDOWN")
    print("=" * 80)

    for result in sorted(all_results, key=lambda x: len(x["unprotected"]) + len(x["partially_protected"]), reverse=True):
        issues = len(result["unprotected"]) + len(result["partially_protected"])
        if issues > 0:
            file_name = Path(result["file"]).name
            print(f"\n{file_name}:")
            print(f"  Total Endpoints: {result['total_endpoints']}")
            print(f"  ✅ Protected: {len(result['protected'])}")
            print(f"  ⚠️  Partial: {len(result['partially_protected'])}")
            print(f"  ❌ Unprotected: {len(result['unprotected'])}")

    print("\n" + "=" * 80)
    print("📋 RECOMMENDED ACTIONS")
    print("=" * 80)
    print("""
1. IMMEDIATE: Fix all CRITICAL issues (write operations on sensitive data)
2. HIGH PRIORITY: Add permission checks to partially protected endpoints
3. MEDIUM PRIORITY: Add permission checks to read-only endpoints
4. Create missing permissions in Permission enum
5. Add new permissions to appropriate roles in ROLE_PERMISSIONS
6. Update MongoDB with new permissions
7. Test all changes thoroughly

Next Steps:
- Review this report
- Decide which endpoints need protection
- Add missing permissions to rbac.py
- Implement permission checks in router files
- Update role assignments
    """)

    print("=" * 80)
    print("✅ AUDIT COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    generate_report()
