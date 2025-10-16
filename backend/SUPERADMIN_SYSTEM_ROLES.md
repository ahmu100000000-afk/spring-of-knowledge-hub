# Superadmin System Role Management

## Issue

Superadmin users could not edit or delete roles marked as "System" type (`is_system: true`), even though they have god-level access.

## Root Cause

The `update_role()` and `delete_role()` methods in `RBACService` had hardcoded checks that blocked ALL users from modifying system roles, without exception for superadmin.

**Before:**
```python
async def update_role(self, role_id: str, updates: Dict[str, Any]) -> RoleModel:
    """Update a role"""
    # Don't allow updating system roles
    role = await self.get_role(role_id)
    if role and role.is_system:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="System roles cannot be modified"
        )
```

## Solution

Modified both methods to accept an optional `current_user_role` parameter and allow superadmin to bypass the system role protection.

### Changes Made

#### 1. Updated `update_role()` in RBACService

**File**: `/app/services/rbac_service.py`

```python
async def update_role(
    self,
    role_id: str,
    updates: Dict[str, Any],
    current_user_role: Optional[str] = None
) -> RoleModel:
    """Update a role"""
    # Don't allow updating system roles unless user is superadmin (god-level)
    role = await self.get_role(role_id)
    if role and role.is_system:
        # Superadmin has god-level access and can modify system roles
        if current_user_role not in ["superadmin"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="System roles cannot be modified. Only superadmin has access."
            )

    # ... rest of method
```

#### 2. Updated `delete_role()` in RBACService

**File**: `/app/services/rbac_service.py`

```python
async def delete_role(
    self,
    role_id: str,
    current_user_role: Optional[str] = None
):
    """Soft delete a role"""
    role = await self.get_role(role_id)
    if role and role.is_system:
        # Superadmin has god-level access and can delete system roles
        if current_user_role not in ["superadmin"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="System roles cannot be deleted. Only superadmin has access."
            )

    await self.update_role(role_id, {"is_active": False}, current_user_role)
```

#### 3. Updated Router Endpoints

**File**: `/app/routers/rbac.py`

**Update Role Endpoint:**
```python
@router.put("/roles/{role_id}", response_model=RoleModel)
async def update_role(
    role_id: str,
    request: UpdateRoleRequest,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.manage_roles"]))
):
    """Update a role (Superadmin can update all roles including system roles)"""
    rbac_service = RBACService(db)
    updates = request.dict(exclude_unset=True)
    current_user_role = current_user.get('role')  # ← Added
    return await rbac_service.update_role(role_id, updates, current_user_role)  # ← Pass role
```

**Delete Role Endpoint:**
```python
@router.delete("/roles/{role_id}")
async def delete_role(
    role_id: str,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.manage_roles"]))
):
    """Soft delete a role (Superadmin can delete all roles including system roles)"""
    rbac_service = RBACService(db)
    current_user_role = current_user.get('role')  # ← Added
    await rbac_service.delete_role(role_id, current_user_role)  # ← Pass role
    return {"message": "Role deleted successfully"}
```

## System Roles Protected

The following roles are marked as `is_system: true`:

1. **superadmin** - God-level access (can modify itself!)
2. **super_admin** - Full system access
3. **branch_admin** - Branch administrator
4. **teacher** - Teacher role
5. **student** - Student role
6. **parent** - Parent role

## Behavior Matrix

| User Role | Can Edit Custom Roles | Can Edit System Roles | Can Delete Custom Roles | Can Delete System Roles |
|-----------|----------------------|----------------------|------------------------|------------------------|
| **superadmin** | ✅ Yes | ✅ Yes | ✅ Yes | ✅ Yes |
| **super_admin** | ✅ Yes | ❌ No | ✅ Yes | ❌ No |
| **hq_admin** | ✅ Yes | ❌ No | ✅ Yes | ❌ No |
| Other roles | ❌ No* | ❌ No | ❌ No* | ❌ No |

*Depends on their specific permissions

## Testing

### Test 1: Superadmin Can Edit System Role

```bash
# As superadmin, update the teacher role (system role)
curl -X PUT http://127.0.0.1:8000/rbac/roles/{teacher_role_id} \
  -H "Authorization: Bearer $SUPERADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "display_name": "Updated Teacher Role",
    "description": "Modified by superadmin"
  }'
```

**Expected Result**: ✅ Success (200 OK)

### Test 2: Non-Superadmin Cannot Edit System Role

```bash
# As super_admin, try to update the teacher role
curl -X PUT http://127.0.0.1:8000/rbac/roles/{teacher_role_id} \
  -H "Authorization: Bearer $SUPER_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "display_name": "Trying to update"
  }'
```

**Expected Result**: ❌ 403 Forbidden
```json
{
  "detail": "System roles cannot be modified. Only superadmin has access."
}
```

### Test 3: Superadmin Can Delete System Role

```bash
# As superadmin, soft-delete a system role
curl -X DELETE http://127.0.0.1:8000/rbac/roles/{role_id} \
  -H "Authorization: Bearer $SUPERADMIN_TOKEN"
```

**Expected Result**: ✅ Success (200 OK)
```json
{
  "message": "Role deleted successfully"
}
```

## Important Notes

### 1. Superadmin Can Modify Itself
⚠️ **Warning**: Superadmin can modify the superadmin role itself. This is intentional but use with extreme caution:
- Can remove permissions from superadmin role
- Can deactivate the superadmin role
- Can change role hierarchy

**Best Practice**: Create a backup superadmin user before modifying the superadmin role.

### 2. Soft Delete Only
The `delete_role()` method performs a **soft delete** by setting `is_active: false`. The role data is preserved in the database.

To restore a deleted role:
```python
await rbac_service.update_role(role_id, {"is_active": True}, "superadmin")
```

### 3. Permission Requirements
Even superadmin users need `system.manage_roles` permission to access these endpoints. The superadmin role has this permission through the `.manage` expansion system.

### 4. Other Roles Cannot Bypass
Even if a custom role is created with `system.manage_roles` permission, only users with the **exact role name** `"superadmin"` can modify system roles. Role-based permissions are not enough.

## Security Implications

✅ **Positive**:
- Prevents accidental modification of critical system roles
- Only god-level superadmin can make system-wide changes
- Other admins are protected from breaking the system

⚠️ **Cautions**:
- Superadmin can break the entire system by modifying system roles
- No additional confirmation required for system role changes
- Changes take effect immediately after cache refresh

**Recommendation**: Implement audit logging for all system role modifications.

## Impact

- ✅ **Breaking Changes**: None
- ✅ **Backward Compatible**: Yes (default parameter values)
- ✅ **Migration Required**: No
- ✅ **Existing Behavior**: Non-superadmin users still blocked as before
- ✅ **New Capability**: Superadmin can now manage all system roles

## Files Modified

1. `/app/services/rbac_service.py` - Added `current_user_role` parameter to `update_role()` and `delete_role()`
2. `/app/routers/rbac.py` - Updated endpoints to pass current user's role to service methods

## Related Documentation

- `SUPERADMIN_GOD_MODE.md` - Superadmin role implementation
- `RBAC_MANAGE_PERMISSIONS.md` - Permission expansion system
- `PERMISSION_EXPANSION_ENHANCEMENT.md` - Sub-resource actions

---

**Status**: ✅ Completed and Deployed
**Date**: 2025-10-07
**Feature**: Superadmin can now edit/delete system roles
**Access Level**: God-mode for superadmin only
