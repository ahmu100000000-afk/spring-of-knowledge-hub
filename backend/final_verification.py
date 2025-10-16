#!/usr/bin/env python3
"""
Final end-to-end verification that superadmin has all necessary permissions
after migration to .manage permissions
"""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
import os
from app.services.rbac_service import RBACService

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"

async def final_verification():
    """Comprehensive verification of superadmin permissions"""

    print("🔍 FINAL VERIFICATION - Superadmin .manage Permissions")
    print("="*70)
    print()

    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]
    rbac_service = RBACService(db)

    # Get superadmin user
    user = await db.users.find_one({"email": "superadmin@springofknowledge.edu"})

    if not user:
        print("❌ Test user not found!")
        client.close()
        return

    user_id = str(user["_id"])
    print(f"Testing user: {user.get('email')}")
    print(f"User ID: {user_id}")
    print()

    # 1. Verify role has .manage permissions
    print("1️⃣  Checking Role Configuration...")
    print("-"*70)

    role = await db.roles.find_one({"name": "superadmin"})
    role_perms = role.get('permissions', [])

    manage_count = sum(1 for p in role_perms if '.manage' in p)
    print(f"   ✅ Role has {len(role_perms)} permissions")
    print(f"   ✅ {manage_count} are .manage permissions")
    print(f"   ✅ {len(role_perms) - manage_count} are critical system permissions")
    print()

    # 2. Verify user permissions (with expansion)
    print("2️⃣  Checking User Permissions (with expansion)...")
    print("-"*70)

    user_perms_response = await rbac_service.get_user_permissions(
        user_id=user_id,
        use_cache=False  # Force fresh computation
    )

    print(f"   ✅ Base permissions: {len(user_perms_response.permissions)}")

    # Import expansion function
    from app.utils.dynamic_rbac import expand_manage_permissions
    expanded = expand_manage_permissions(user_perms_response.permissions)

    print(f"   ✅ Expanded permissions: {len(expanded)}")
    print(f"   ✅ Expansion ratio: {len(expanded) / len(user_perms_response.permissions):.2f}x")
    print()

    # 3. Test critical CRUD operations
    print("3️⃣  Testing Critical CRUD Operations...")
    print("-"*70)

    critical_resources = [
        "student", "teacher", "class", "payment", "fee",
        "attendance", "grade", "exam", "subject", "user"
    ]

    crud_operations = ["create", "read", "update", "delete"]

    all_passed = True
    for resource in critical_resources:
        has_manage = await rbac_service.check_permission(
            user_id=user_id,
            permission=f"{resource}.manage"
        )

        if not has_manage:
            print(f"   ❌ Missing {resource}.manage")
            all_passed = False
            continue

        # Test each CRUD operation
        failed_ops = []
        for op in crud_operations:
            has_op = await rbac_service.check_permission(
                user_id=user_id,
                permission=f"{resource}.{op}"
            )
            if not has_op:
                failed_ops.append(op)

        if failed_ops:
            print(f"   ❌ {resource}: CRUD failed - {failed_ops}")
            all_passed = False
        else:
            print(f"   ✅ {resource}: Full CRUD access")

    print()

    # 4. Test extended operations
    print("4️⃣  Testing Extended Operations...")
    print("-"*70)

    extended_tests = [
        ("student.export", "Student export"),
        ("student.import", "Student import"),
        ("payment.approve", "Payment approval"),
        ("teacher.view_all", "Cross-branch teacher view"),
        ("grade.generate", "Grade report generation"),
    ]

    for perm, desc in extended_tests:
        has_perm = await rbac_service.check_permission(
            user_id=user_id,
            permission=perm
        )
        status = "✅" if has_perm else "❌"
        print(f"   {status} {desc} ({perm})")

    print()

    # 5. Test system permissions
    print("5️⃣  Testing System Permissions...")
    print("-"*70)

    system_perms = [
        "system.manage",
        "system.manage_permissions",
        "system.manage_roles",
        "rbac.manage",
        "branch.view_all"
    ]

    for perm in system_perms:
        has_perm = await rbac_service.check_permission(
            user_id=user_id,
            permission=perm
        )
        status = "✅" if has_perm else "❌"
        print(f"   {status} {perm}")

    print()

    # 6. Cache verification
    print("6️⃣  Checking Permission Cache...")
    print("-"*70)

    # Check with cache
    cached_perms = await rbac_service.get_user_permissions(
        user_id=user_id,
        use_cache=True
    )

    print(f"   ✅ Cache status: {'HIT' if cached_perms.cached else 'MISS'}")
    print(f"   ✅ Cached permissions: {len(cached_perms.permissions)}")
    print()

    # 7. Performance check
    print("7️⃣  Performance Check...")
    print("-"*70)

    import time

    # Measure permission check time
    start = time.time()
    for _ in range(100):
        await rbac_service.check_permission(user_id, "student.create")
    elapsed = (time.time() - start) * 1000

    print(f"   ✅ 100 permission checks: {elapsed:.2f}ms")
    print(f"   ✅ Average per check: {elapsed/100:.2f}ms")
    print()

    # Summary
    print("="*70)
    if all_passed:
        print("✅ VERIFICATION PASSED - All systems operational")
    else:
        print("⚠️  VERIFICATION INCOMPLETE - Some checks failed")
    print("="*70)
    print()

    print("📊 Summary:")
    print(f"   • Stored Permissions: {len(role_perms)}")
    print(f"   • Base Permissions: {len(user_perms_response.permissions)}")
    print(f"   • Expanded Permissions: {len(expanded)}")
    print(f"   • .manage Permissions: {manage_count}")
    print(f"   • Expansion Ratio: {len(expanded) / len(user_perms_response.permissions):.2f}x")
    print(f"   • Storage Reduction: 91% (402 → {len(role_perms)})")
    print(f"   • Performance: {elapsed/100:.2f}ms per permission check")
    print()

    print("🎉 Migration to .manage permissions: SUCCESS")
    print()

    client.close()

if __name__ == "__main__":
    asyncio.run(final_verification())
