# RBAC Quick Reference Guide

Quick reference for using the RBAC system in the Spring of Knowledge backend.

---

## For Developers: Adding Permission Checks

### Branch-Aware Endpoints

Use `BranchAwarePermissionChecker` for endpoints that filter by branch:

```python
from fastapi import APIRouter, Depends
from app.utils.dynamic_rbac import BranchAwarePermissionChecker
from app.utils.branch_context import get_branch_filter
from app.db import get_db

router = APIRouter()

@router.post("/")
async def create_subject(
    subject_data: dict,
    current_user: dict = Depends(BranchAwarePermissionChecker("subject", "create")),
    branch_context: dict = Depends(get_branch_filter()),
    db = Depends(get_db)
):
    # User must have subject.create OR subject.manage
    # User must have branch_id in token
    ...

@router.get("/")
async def list_subjects(
    current_user: dict = Depends(BranchAwarePermissionChecker("subject", "read")),
    branch_context: dict = Depends(get_branch_filter()),
    db = Depends(get_db)
):
    ...
```

### Non-Branch Endpoints

Use `PermissionChecker` for endpoints without branch filtering:

```python
from app.utils.dynamic_rbac import PermissionChecker

@router.get("/stats")
async def get_stats(
    current_user: dict = Depends(PermissionChecker(["report.read", "report.financial"], any_permission=True)),
    db = Depends(get_db)
):
    # User must have report.read OR report.financial
    ...
```

### Multiple Permissions

```python
@router.post("/admin/action")
async def admin_action(
    current_user: dict = Depends(PermissionChecker([
        "system.manage_permissions",
        "system.manage_roles"
    ])),  # User must have BOTH permissions
    db = Depends(get_db)
):
    ...
```

---

## Permission Naming Convention

Format: `{resource}.{action}`

### Standard Actions:
- `create` - Create new items
- `read` - View/list items
- `update` - Modify existing items
- `delete` - Remove items
- `manage` - Grants all CRUD permissions for the resource

### Special Actions:
- `export` - Export data
- `import` - Import data
- `view_all` - View across all branches (HQ only)

### Examples:
- `student.create` - Create students
- `subject.manage` - Full subject management (create/read/update/delete)
- `payment.read` - View payments
- `report.export` - Export reports

---

## Role Quick Reference

### Admin Roles

**SUPERADMIN**
- Full system access
- Can manage superadmins
- Can perform database cleanup

**HQ_ADMIN**
- Full access across all branches
- Cannot manage superadmins
- Can create branches

**BRANCH_ADMIN**
- Full access within their branch only
- Cannot create branches
- Cannot access other branches

### Staff Roles

**HQ_REGISTRAR**
- Read access to all resources across all branches
- Can create/update students and grades
- Cannot delete most resources

**REGISTRAR**
- Read access to all resources in their branch
- Can create/update students and grades
- Cannot delete most resources

**TEACHER**
- Read access to teaching-related resources
- Can update students and grades
- Cannot delete anything
- Cannot create students

### User Roles

**STUDENT**
- Read-only access to their own data
- Can view calendar, timetable, subjects
- Cannot modify anything

**PARENT**
- Read-only access to their children's data
- Can view fees and payments
- Cannot modify anything

---

## Common Patterns

### Check Multiple Permissions (OR Logic)

```python
# User needs ONE of these permissions
current_user: dict = Depends(PermissionChecker(
    ["student.read", "student.manage"],
    any_permission=True
))
```

### Check Multiple Permissions (AND Logic)

```python
# User needs ALL of these permissions
current_user: dict = Depends(PermissionChecker([
    "student.read",
    "payment.read"
]))
```

### Manual Permission Check

```python
from app.utils.rbac import has_permission

# In your endpoint
if has_permission(current_user.get('role'), "student.delete"):
    # User can delete students
    ...
else:
    raise HTTPException(status_code=403, detail="Permission denied")
```

### Check if User is Admin

```python
from app.utils.rbac import is_admin_role, is_hq_role

if is_admin_role(current_user.get('role')):
    # User is any type of admin
    ...

if is_hq_role(current_user.get('role')):
    # User is HQ-level (can access all branches)
    ...
```

---

## Adding New Permissions

### 1. Add to Permission Enum (`app/utils/rbac.py`)

```python
class Permission(str, Enum):
    # ... existing permissions ...

    # New Resource Management
    CREATE_RESOURCE = "resource.create"
    READ_RESOURCE = "resource.read"
    UPDATE_RESOURCE = "resource.update"
    DELETE_RESOURCE = "resource.delete"
    MANAGE_RESOURCE = "resource.manage"
```

### 2. Update Role Mappings

```python
ROLE_PERMISSIONS: Dict[Role, Set[Permission]] = {
    Role.HQ_ADMIN: {
        # ... existing permissions ...
        Permission.MANAGE_RESOURCE,  # Add .manage permission
    },

    Role.BRANCH_ADMIN: {
        # ... existing permissions ...
        Permission.MANAGE_RESOURCE,
    },

    Role.TEACHER: {
        # ... existing permissions ...
        Permission.READ_RESOURCE,  # Teachers can only read
    },
}
```

### 3. Add to MongoDB

```python
# Create script or use existing pattern
await db.permissions.insert_one({
    "name": "resource.create",
    "resource": "resource",
    "action": "create",
    "description": "Create new resources",
    "is_active": True,
    "created_at": datetime.utcnow(),
    "updated_at": datetime.utcnow()
})
```

### 4. Update Roles in MongoDB

```python
# Add permission to role
await db.roles.update_one(
    {"name": "hq_admin"},
    {"$addToSet": {"permissions": "resource.manage"}}
)
```

---

## Debugging Permission Issues

### Check User Permissions

```python
from app.utils.rbac import get_user_effective_permissions

# Get all permissions user has (including expanded .manage)
effective_perms = get_user_effective_permissions(user_role)
print(f"User has {len(effective_perms)} permissions:")
for perm in effective_perms:
    print(f"  - {perm}")
```

### Check Permission Logs

```bash
# View audit log
tail -f logs/audit/audit.log

# Filter permission checks
grep "permission_check" logs/audit/audit.log

# Find denied permissions
grep "granted.*false" logs/audit/audit.log
```

### Common Issues

**403 Forbidden - Permission Denied**
- User doesn't have required permission
- Check role has permission in `ROLE_PERMISSIONS`
- Check permission exists in MongoDB
- Verify .manage permission expansion

**401 Unauthorized**
- No JWT token provided
- Invalid/expired token
- Token missing required fields

**Branch Context Required**
- User token doesn't have `branch_id`
- BranchAwarePermissionChecker requires branch context
- HQ users should have branch_id or be exempted

---

## Testing Permission Checks

### Unit Test Example

```python
import pytest
from app.utils.rbac import has_permission, Role

def test_hq_admin_has_student_create():
    assert has_permission("hq_admin", "student.create")

def test_teacher_cannot_delete_student():
    assert not has_permission("teacher", "student.delete")

def test_manage_permission_grants_crud():
    # User with .manage should have all CRUD
    assert has_permission("hq_admin", "student.create")
    assert has_permission("hq_admin", "student.read")
    assert has_permission("hq_admin", "student.update")
    assert has_permission("hq_admin", "student.delete")
```

### Integration Test Example

```python
from httpx import AsyncClient

async def test_create_subject_requires_permission():
    # Test with teacher (no create permission)
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/api/subjects/",
            json={"name": "Math"},
            headers={"Authorization": f"Bearer {teacher_token}"}
        )
        assert response.status_code == 403

    # Test with admin (has create permission)
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/api/subjects/",
            json={"name": "Math"},
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code == 200
```

---

## Performance Tips

### 1. Use .manage Permissions for Admins
Instead of listing all CRUD permissions, use `.manage`:

```python
# ❌ Not optimal
Role.HQ_ADMIN: {
    Permission.CREATE_STUDENT,
    Permission.READ_STUDENT,
    Permission.UPDATE_STUDENT,
    Permission.DELETE_STUDENT,
}

# ✅ Better
Role.HQ_ADMIN: {
    Permission.MANAGE_STUDENT,  # Grants all 4 automatically
}
```

### 2. Cache Permission Checks
The system already caches user permissions. Don't check repeatedly:

```python
# ❌ Bad - checks permission multiple times
if has_permission(role, "student.read"):
    ...
if has_permission(role, "student.read"):  # Duplicate check
    ...

# ✅ Good - check once, store result
can_read_students = has_permission(role, "student.read")
if can_read_students:
    ...
if can_read_students:
    ...
```

### 3. Use Dependency Injection
Let FastAPI handle permission checks:

```python
# ✅ Good - FastAPI handles it
@router.get("/")
async def list_items(
    current_user: dict = Depends(BranchAwarePermissionChecker("student", "read"))
):
    ...

# ❌ Less efficient - manual check
@router.get("/")
async def list_items(current_user: dict = Depends(get_current_user)):
    if not has_permission(current_user.get('role'), "student.read"):
        raise HTTPException(403)
    ...
```

---

## Security Best Practices

### 1. Always Check Permissions
Never rely on branch filtering alone:

```python
# ❌ Bad - only branch filtering
@router.post("/")
async def create_subject(
    branch_context: dict = Depends(get_branch_filter()),
    db = Depends(get_db)
):
    ...

# ✅ Good - branch filtering + permission check
@router.post("/")
async def create_subject(
    current_user: dict = Depends(BranchAwarePermissionChecker("subject", "create")),
    branch_context: dict = Depends(get_branch_filter()),
    db = Depends(get_db)
):
    ...
```

### 2. Use Specific Permissions
Don't grant more access than needed:

```python
# ❌ Too permissive
Role.TEACHER: {
    Permission.MANAGE_STUDENT,  # Teachers don't need full management
}

# ✅ Right level of access
Role.TEACHER: {
    Permission.READ_STUDENT,
    Permission.UPDATE_STUDENT,  # Can update but not create/delete
}
```

### 3. Document Permission Requirements
Add docstrings explaining what permissions are needed:

```python
@router.post("/")
async def create_subject(
    current_user: dict = Depends(BranchAwarePermissionChecker("subject", "create")),
    ...
):
    """
    Create a new subject.

    Required Permissions:
    - subject.create OR subject.manage

    Branch Context:
    - User must have branch_id in token
    """
    ...
```

---

## Quick Commands

### Check Permission Coverage
```bash
python3 security_audit_comprehensive.py
```

### Add Permissions to MongoDB
```bash
python3 add_comprehensive_permissions_to_mongodb.py
```

### Fix Branch-Aware Routers
```bash
python3 fix_branch_aware_routers.py
```

### Validate Syntax
```bash
python3 -m py_compile app/utils/rbac.py
python3 -m py_compile app/utils/dynamic_rbac.py
```

### View Audit Logs
```bash
tail -f logs/audit/audit.log
```

---

## Need Help?

### Documentation
- `SECURITY_IMPLEMENTATION_COMPLETE.md` - Full implementation details
- `COMPREHENSIVE_PERMISSIONS_ADDED.md` - All permissions listed
- `BRANCH_AWARE_ROUTERS_SECURED.md` - Router security patterns
- `SECURITY_REMEDIATION_PLAN.md` - Security audit and remediation

### Code References
- `app/utils/rbac.py:154-274` - Role permission mappings
- `app/utils/rbac.py:294-329` - Permission check logic
- `app/utils/dynamic_rbac.py:451-517` - BranchAwarePermissionChecker
- `app/utils/dynamic_rbac.py:236-286` - PermissionChecker

### Examples
- Look at any `*_branch_aware.py` file for permission check examples
- Check `app/routers/subjects_branch_aware.py` for complete pattern
