"""
RBAC management API routes
"""
from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, status, Request
from fastapi.responses import Response
from bson import ObjectId
from ..db import get_db
from ..services.rbac_service import RBACService
from ..models.rbac import (
    CreatePermissionRequest, UpdatePermissionRequest, PermissionModel,
    CreateRoleRequest, UpdateRoleRequest, RoleModel, RoleWithPermissionsModel,
    AssignRoleRequest, RevokeRoleRequest, UpdateRoleAssignmentRequest, UserRoleModel,
    UserPermissionsResponse, ResourceType, ActionType
)
from ..utils.dynamic_rbac import (
    get_current_user_permissions, PermissionChecker, get_current_user
)
from ..utils.audit_logger import get_audit_logger, AuditAction
from ..utils.validation import convert_objectid_to_string

router = APIRouter(tags=["RBAC Management"])


class AdminPermissionChecker:
    """Permission checker with admin role fallback for RBAC endpoints"""

    def __init__(self, permissions: List[str]):
        self.permissions = permissions

    async def __call__(
        self,
        request: Request,
        current_user: dict = Depends(get_current_user_permissions),
        db = Depends(get_db)
    ) -> dict:
        """Check permissions with admin fallback"""
        try:
            # Ensure current_user exists
            if not current_user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required",
                    headers={"WWW-Authenticate": "Bearer"},
                )

            # Allow admin roles to access RBAC endpoints
            user_role = current_user.get('role', '').lower()
            admin_roles = ['admin', 'superadmin', 'superadmin', 'super_admin', 'hqadmin', 'hq_admin']

            if user_role in admin_roles:
                print(f"DEBUG RBAC: Admin access granted for role: {user_role}")
                return current_user

            # For non-admin users, check dynamic RBAC permissions
            # User already has permissions loaded from get_current_user_permissions
            user_permissions = set(current_user.get('permissions', []))
            required_permissions = set(self.permissions)

            missing = required_permissions - user_permissions
            if missing:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied. Missing permissions: {', '.join(missing)}"
                )

            return current_user

        except HTTPException:
            # Re-raise HTTP exceptions as-is (401, 403, etc.)
            raise
        except Exception as e:
            print(f"DEBUG RBAC: Unexpected error in AdminPermissionChecker: {e}")
            import traceback
            traceback.print_exc()

            # Return 403 for unexpected errors instead of 500
            # This ensures CORS headers are properly sent
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permission check failed"
            )


# Permission Management Routes

@router.post(
    "/permissions",
    response_model=PermissionModel
)
async def create_permission(
    request: CreatePermissionRequest,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.manage_permissions"]))
):
    """Create a new permission (Super Admin only)"""
    rbac_service = RBACService(db)
    audit_logger = get_audit_logger()

    result = await rbac_service.create_permission(request)

    # Log permission creation
    await audit_logger.log_event(
        action="permission_created",
        resource_type="permission",
        resource_id=result.id,
        user_id=current_user['user_id'],
        details={
            "permission_name": request.name,
            "resource": request.resource,
            "action": request.action,
            "description": request.description
        },
        success=True
    )

    return result


@router.get(
    "/permissions",
    response_model=List[PermissionModel]
)
async def list_permissions(
    resource: Optional[ResourceType] = Query(None),
    action: Optional[ActionType] = Query(None),
    is_active: bool = Query(True),
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.view_permissions"]))
):
    """List all permissions with optional filters"""
    rbac_service = RBACService(db)
    return await rbac_service.list_permissions(resource, action, is_active)


@router.get(
    "/permissions/{permission_id}",
    response_model=PermissionModel
)
async def get_permission(
    permission_id: str,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.view_permissions"]))
):
    """Get a specific permission by ID"""
    rbac_service = RBACService(db)
    permission = await rbac_service.get_permission(permission_id)
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Permission with ID '{permission_id}' not found"
        )
    return permission


@router.put(
    "/permissions/{permission_id}",
    response_model=PermissionModel
)
async def update_permission(
    permission_id: str,
    request: UpdatePermissionRequest,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.manage_permissions"]))
):
    """Update a permission (Super Admin only)"""
    rbac_service = RBACService(db)
    audit_logger = get_audit_logger()

    updates = request.dict(exclude_unset=True)
    result = await rbac_service.update_permission(permission_id, updates)

    # Log permission update
    await audit_logger.log_event(
        action="permission_updated",
        resource_type="permission",
        resource_id=permission_id,
        user_id=current_user['user_id'],
        details={
            "updated_fields": updates
        },
        success=True
    )

    return result


@router.delete(
    "/permissions/{permission_id}"
)
async def delete_permission(
    permission_id: str,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.manage_permissions"]))
):
    """Soft delete a permission (Super Admin only)"""
    rbac_service = RBACService(db)
    audit_logger = get_audit_logger()

    await rbac_service.delete_permission(permission_id)

    # Log permission deletion
    await audit_logger.log_event(
        action="permission_deleted",
        resource_type="permission",
        resource_id=permission_id,
        user_id=current_user['user_id'],
        details={},
        success=True
    )

    return {"message": "Permission deleted successfully"}


# Role Management Routes

@router.post(
    "/roles",
    response_model=RoleModel
)
async def create_role(
    request: CreateRoleRequest,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.manage_roles"]))
):
    """Create a new role (Super Admin only)"""
    rbac_service = RBACService(db)
    audit_logger = get_audit_logger()

    result = await rbac_service.create_role(request)

    # Log role creation
    await audit_logger.log_event(
        action="role_created",
        resource_type="role",
        resource_id=result.id,
        user_id=current_user['user_id'],
        details={
            "role_name": request.name,
            "display_name": request.display_name,
            "permissions_count": len(request.permissions),
            "branch_specific": request.branch_specific,
            "priority": request.priority
        },
        success=True
    )

    return result


@router.get(
    "/roles",
    response_model=List[RoleWithPermissionsModel]
)
async def list_roles(
    is_active: bool = Query(True),
    branch_specific: Optional[bool] = Query(None),
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.view_roles"]))
):
    """List all roles with expanded permission details"""
    rbac_service = RBACService(db)
    return await rbac_service.list_roles_with_permissions(is_active, branch_specific)


@router.get(
    "/roles/{role_id}",
    response_model=RoleModel
)
async def get_role(
    role_id: str,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.view_roles"]))
):
    """Get a specific role by ID"""
    rbac_service = RBACService(db)
    role = await rbac_service.get_role(role_id)
    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Role with ID '{role_id}' not found"
        )
    return role


@router.put(
    "/roles/{role_id}",
    response_model=RoleModel
)
async def update_role(
    role_id: str,
    request: UpdateRoleRequest,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.manage_roles"]))
):
    """Update a role (Superadmin can update all roles including system roles)"""
    rbac_service = RBACService(db)
    audit_logger = get_audit_logger()

    updates = request.dict(exclude_unset=True)
    current_user_role = current_user.get('role')
    result = await rbac_service.update_role(role_id, updates, current_user_role)

    # Log role update
    await audit_logger.log_event(
        action="role_updated",
        resource_type="role",
        resource_id=role_id,
        user_id=current_user['user_id'],
        details={
            "updated_fields": updates
        },
        success=True
    )

    return result


@router.delete(
    "/roles/{role_id}"
)
async def delete_role(
    role_id: str,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.manage_roles"]))
):
    """Soft delete a role (Superadmin can delete all roles including system roles)"""
    rbac_service = RBACService(db)
    audit_logger = get_audit_logger()

    current_user_role = current_user.get('role')
    await rbac_service.delete_role(role_id, current_user_role)

    # Log role deletion
    await audit_logger.log_event(
        action="role_deleted",
        resource_type="role",
        resource_id=role_id,
        user_id=current_user['user_id'],
        details={},
        success=True
    )

    return {"message": "Role deleted successfully"}


# User Role Assignment Routes

@router.post(
    "/users/{user_id}/roles",
    response_model=UserRoleModel
)
async def assign_role_to_user(
    user_id: str,
    request: AssignRoleRequest,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["user.manage_roles"]))
):
    """Assign a role to a user"""
    rbac_service = RBACService(db)
    audit_logger = get_audit_logger()

    request.user_id = user_id
    request.granted_by = current_user['user_id']

    result = await rbac_service.assign_role(request)

    # Log the role assignment
    await audit_logger.log_event(
        action="role_assigned",
        resource_type="user_role_assignment",
        resource_id=user_id,
        user_id=current_user['user_id'],
        details={
            "target_user_id": user_id,
            "role_id": request.role_id,
            "branch_id": request.branch_id,
            "expires_at": request.expires_at.isoformat() if request.expires_at else None
        },
        success=True
    )

    return result


@router.delete(
    "/users/{user_id}/roles/{role_id}"
)
async def revoke_role_from_user(
    user_id: str,
    role_id: str,
    branch_id: Optional[str] = Query(None),
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["user.manage_roles"]))
):
    """Revoke a role from a user"""
    rbac_service = RBACService(db)
    audit_logger = get_audit_logger()

    await rbac_service.revoke_role(user_id, role_id, branch_id)

    # Log the role revocation
    await audit_logger.log_event(
        action="role_revoked",
        resource_type="user_role_assignment",
        resource_id=user_id,
        user_id=current_user['user_id'],
        details={
            "target_user_id": user_id,
            "role_id": role_id,
            "branch_id": branch_id
        },
        success=True
    )

    return {"message": "Role revoked successfully"}


@router.patch(
    "/users/{user_id}/roles/{role_id}"
)
async def update_role_assignment(
    user_id: str,
    role_id: str,
    request: UpdateRoleAssignmentRequest,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["user.manage_roles"]))
):
    """Update a role assignment (branch, expiry, or active status)"""
    rbac_service = RBACService(db)
    audit_logger = get_audit_logger()

    # Build the update query
    update_data = {}
    if request.branch_id is not None:
        update_data["branch_id"] = request.branch_id
    if request.expires_at is not None:
        update_data["expires_at"] = request.expires_at
    if request.is_active is not None:
        update_data["is_active"] = request.is_active

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields to update"
        )

    # Find and update the role assignment
    user_roles_collection = db["user_role_assignments"]

    # Build query to find the specific assignment
    query = {
        "user_id": user_id,
        "role_id": role_id
    }

    # If branch_id is being updated, we need to know which assignment to update
    # For now, we'll update all assignments for this user/role combo
    # In a real system, you might want to be more specific

    result = await user_roles_collection.update_many(
        query,
        {"$set": update_data}
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Role assignment not found"
        )

    # Log the role assignment update
    await audit_logger.log_event(
        action="role_assignment_updated",
        resource_type="user_role_assignment",
        resource_id=user_id,
        user_id=current_user['user_id'],
        details={
            "target_user_id": user_id,
            "role_id": role_id,
            "updated_fields": update_data,
            "updated_count": result.modified_count
        },
        success=True
    )

    return {"message": "Role assignment updated successfully", "updated_count": result.modified_count}


@router.get(
    "/users/{user_id}/roles",
    response_model=List[UserRoleModel]
)
async def get_user_roles(
    user_id: str,
    branch_id: Optional[str] = Query(None),
    db=Depends(get_db),
    current_user=Depends(get_current_user_permissions)
):
    """Get all roles assigned to a user"""
    # Users can view their own roles
    if user_id != current_user['user_id']:
        # Otherwise need permission
        checker = PermissionChecker(["user.view_roles", "user.manage"], any_permission=True)
        await checker(None, current_user)

    rbac_service = RBACService(db)
    return await rbac_service.get_user_roles(user_id, branch_id)


@router.get(
    "/users/{user_id}/permissions",
    response_model=UserPermissionsResponse
)
async def get_user_permissions(
    user_id: str,
    branch_id: Optional[str] = Query(None),
    use_cache: bool = Query(True),
    db=Depends(get_db),
    current_user=Depends(get_current_user_permissions)
):
    """Get all permissions for a user (with .manage expansion)"""
    from ..utils.dynamic_rbac import expand_manage_permissions

    # Users can view their own permissions
    if user_id != current_user['user_id']:
        # Otherwise need permission
        checker = PermissionChecker(["user.view_permissions", "user.manage"], any_permission=True)
        await checker(None, current_user)

    rbac_service = RBACService(db)
    perms_response = await rbac_service.get_user_permissions(user_id, branch_id, use_cache)

    # Expand .manage permissions to include all related CRUD operations
    expanded_permissions = expand_manage_permissions(perms_response.permissions)
    perms_response.permissions = list(expanded_permissions)

    return perms_response


# Current User Routes

@router.get(
    "/me/permissions",
    response_model=UserPermissionsResponse
)
async def get_my_permissions(
    branch_id: Optional[str] = Query(None),
    db=Depends(get_db),
    current_user=Depends(get_current_user_permissions)
):
    """Get current user's permissions (with .manage expansion)"""
    from ..utils.dynamic_rbac import expand_manage_permissions

    rbac_service = RBACService(db)
    perms_response = await rbac_service.get_user_permissions(
        current_user['user_id'],
        branch_id or current_user.get('branch_id'),
        use_cache=True
    )

    # Expand .manage permissions to include all related CRUD operations
    expanded_permissions = expand_manage_permissions(perms_response.permissions)

    # Return response with expanded permissions
    perms_response.permissions = list(expanded_permissions)

    return perms_response


@router.get(
    "/me/roles",
    response_model=List[UserRoleModel]
)
async def get_my_roles(
    branch_id: Optional[str] = Query(None),
    db=Depends(get_db),
    current_user=Depends(get_current_user_permissions)
):
    """Get current user's roles"""
    rbac_service = RBACService(db)
    return await rbac_service.get_user_roles(
        current_user['user_id'],
        branch_id or current_user.get('branch_id')
    )


@router.post(
    "/me/check-permission"
)
async def check_my_permission(
    permission: str,
    branch_id: Optional[str] = Query(None),
    db=Depends(get_db),
    current_user=Depends(get_current_user_permissions)
):
    """
    Check if current user has a specific permission.

    ⚠️ WARNING: This endpoint should ONLY be used for server-side permission checks.
    Frontend should check permissions locally using the permissions array from /auth/me

    IMPORTANT: This endpoint accepts ONLY ONE permission at a time.
    Do NOT send comma-separated permissions or multiple permissions in the query string.

    Example: ?permission=student.create  ✅ CORRECT
    Example: ?permission=student.create,student.read  ❌ WRONG - Will cause 520 error
    """
    # Validate that permission is a single permission (no commas)
    if ',' in permission:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This endpoint accepts only ONE permission at a time. Do not send comma-separated permissions. Frontend should check permissions locally using the permissions array from /auth/me endpoint."
        )

    # Check if permission string is too long (likely batch check)
    if len(permission) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Permission string too long. This endpoint is for checking a single permission only. Frontend should check permissions locally using /auth/me endpoint."
        )

    rbac_service = RBACService(db)
    has_permission = await rbac_service.check_permission(
        current_user['user_id'],
        permission,
        branch_id or current_user.get('branch_id')
    )
    return {
        "permission": permission,
        "has_permission": has_permission,
        "user_id": current_user['user_id'],
        "branch_id": branch_id or current_user.get('branch_id')
    }


# Cache Management Routes

@router.post(
    "/cache/invalidate/user/{user_id}"
)
async def invalidate_user_cache(
    user_id: str,
    branch_id: Optional[str] = Query(None),
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.manage_cache"]))
):
    """Invalidate permission cache for a specific user"""
    rbac_service = RBACService(db)
    await rbac_service.invalidate_user_cache(user_id, branch_id)
    return {"message": "User cache invalidated successfully"}


@router.post(
    "/cache/invalidate/role/{role_name}"
)
async def invalidate_role_cache(
    role_name: str,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.manage_cache"]))
):
    """Invalidate permission cache for all users with a specific role"""
    rbac_service = RBACService(db)
    await rbac_service.invalidate_role_cache(role_name)
    return {"message": "Role cache invalidated successfully"}


@router.post(
    "/cache/invalidate/all"
)
async def invalidate_all_cache(
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.manage_cache"]))
):
    """Invalidate all permission cache"""
    rbac_service = RBACService(db)
    await rbac_service.invalidate_all_cache()
    return {"message": "All cache invalidated successfully"}


# Migration Route

@router.post(
    "/migrate"
)
async def migrate_rbac(
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.migrate"]))
):
    """Migrate from static RBAC to dynamic RBAC (Super Admin only)"""
    from ..utils.dynamic_rbac import migrate_static_to_dynamic

    try:
        await migrate_static_to_dynamic(db)
        return {"message": "RBAC migration completed successfully"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Migration failed: {str(e)}"
        )


# Additional RBAC endpoints for management interface

@router.get(
    "/users-with-roles"
)
async def get_users_with_roles(
    branch_id: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.view_roles", "users.manage"]))
):
    """Get all users with their assigned roles"""
    rbac_service = RBACService(db)

    # Get users collection
    users_collection = db.users
    roles_collection = db.roles

    # Build query for users
    user_query = {}
    if branch_id:
        user_query["branch_id"] = branch_id

    # Get users with pagination
    users_cursor = users_collection.find(user_query).skip(skip).limit(limit)
    users = await users_cursor.to_list(length=limit)

    # Get roles for each user
    result = []
    for user in users:
        user_id = str(user["_id"])

        # Get user roles (including inactive ones for management interface)
        user_roles = await rbac_service.get_user_roles(user_id, branch_id, include_inactive=True)

        # Build roles list with role details
        roles_list = []
        for role in user_roles:
            # Get role details - use get_role which handles both ObjectId and name
            role_details = await rbac_service.get_role(role.role_id)
            role_name = role_details.name if role_details else "Unknown"
            role_display_name = role_details.display_name if role_details else "Unknown"

            roles_list.append({
                "id": role.role_id,
                "name": role_name,
                "display_name": role_display_name,
                "branch_id": convert_objectid_to_string(role.branch_id),
                "granted_at": role.granted_at,
                "granted_by": role.granted_by,
                "is_active": role.is_active,
                "expires_at": role.expires_at
            })

        result.append({
            "user_id": user_id,
            "email": user.get("email", ""),
            "full_name": user.get("full_name", ""),
            "branch_id": convert_objectid_to_string(user.get("branch_id")),
            "is_active": user.get("is_active", True),
            "roles": roles_list
        })

    # Get total count
    total_count = await users_collection.count_documents(user_query)

    return {
        "users": result,
        "total": total_count,
        "skip": skip,
        "limit": limit
    }


@router.get(
    "/stats"
)
async def get_rbac_stats(
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.view_permissions", "system.view_roles"]))
):
    """Get RBAC system statistics for the overview page"""
    try:
        from datetime import timedelta

        # Get permissions stats
        permissions_collection = db.permissions
        total_permissions = await permissions_collection.count_documents({})
        active_permissions = await permissions_collection.count_documents({"is_active": True})

        # Get roles stats
        roles_collection = db.roles
        total_roles = await roles_collection.count_documents({})
        active_roles = await roles_collection.count_documents({"is_active": True})
        system_roles = await roles_collection.count_documents({"is_system": True})

        # Get users stats
        users_collection = db.users
        total_users = await users_collection.count_documents({})
        active_users = await users_collection.count_documents({"is_active": True})

        # Get user role assignments stats - count unique users with active role assignments
        user_roles_collection = db.user_role_assignments
        users_with_roles_pipeline = [
            {
                "$match": {
                    "is_active": True,
                    "$or": [
                        {"expires_at": None},
                        {"expires_at": {"$gt": datetime.utcnow()}}
                    ]
                }
            },
            {"$group": {"_id": "$user_id"}},
            {"$count": "total"}
        ]
        users_with_roles_result = await user_roles_collection.aggregate(users_with_roles_pipeline).to_list(1)
        users_with_roles = users_with_roles_result[0]["total"] if users_with_roles_result else 0

        # Get real audit stats
        audit_collection = db.audit_logs
        now = datetime.utcnow()
        today_start = datetime(now.year, now.month, now.day)

        # Today's entries
        today_entries = await audit_collection.count_documents({
            "timestamp": {"$gte": today_start}
        })

        # Success rate
        total_audit_entries = await audit_collection.count_documents({})
        if total_audit_entries > 0:
            success_count = await audit_collection.count_documents({"success": True})
            success_rate = (success_count / total_audit_entries * 100)
        else:
            success_rate = 0

        # Failed actions
        failed_count = await audit_collection.count_documents({"success": False})

        # Recent activity stats
        one_hour_ago = now - timedelta(hours=1)

        # Count permissions created today
        permissions_created_today = await permissions_collection.count_documents({
            "created_at": {"$gte": today_start}
        })

        # Count roles updated in last hour
        roles_updated_hour = await roles_collection.count_documents({
            "updated_at": {"$gte": one_hour_ago}
        })

        # Count user role assignments today
        users_assigned_today = await user_roles_collection.count_documents({
            "assigned_at": {"$gte": today_start}
        })

        return {
            "permissions": {
                "total": total_permissions,
                "active": active_permissions,
                "inactive": total_permissions - active_permissions
            },
            "roles": {
                "total": total_roles,
                "active": active_roles,
                "inactive": total_roles - active_roles,
                "system": system_roles,
                "custom": total_roles - system_roles
            },
            "users": {
                "total": total_users,
                "withRoles": users_with_roles,
                "withoutRoles": total_users - users_with_roles,
                "active": active_users
            },
            "audit": {
                "todayEntries": today_entries,
                "successRate": round(success_rate, 1),
                "failedActions": failed_count
            },
            "recentActivity": {
                "permissionsCreatedToday": permissions_created_today,
                "rolesUpdatedLastHour": roles_updated_hour,
                "usersAssignedToday": users_assigned_today,
                "auditEntriesToday": today_entries
            }
        }
    except Exception as e:
        print(f"Error getting RBAC stats: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get RBAC stats: {str(e)}"
        )


@router.get(
    "/audit"
)
async def get_audit_log(
    user_id: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    resource: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=1000),
    sort_field: str = Query("timestamp"),
    sort_direction: str = Query("desc"),
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.view_audit"]))
):
    """Get audit log entries with filtering and pagination"""

    audit_collection = db.audit_logs

    # Build query filter
    query_filter = {}

    if user_id:
        query_filter["user.id"] = user_id

    if action:
        query_filter["action"] = action

    if resource:
        query_filter["resource.type"] = resource

    # Date filtering
    if start_date or end_date:
        date_filter = {}
        if start_date:
            try:
                date_filter["$gte"] = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            except ValueError:
                pass
        if end_date:
            try:
                date_filter["$lte"] = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
            except ValueError:
                pass
        if date_filter:
            query_filter["timestamp"] = date_filter

    # Get total count
    total_count = await audit_collection.count_documents(query_filter)

    # Build sort
    sort_dir = -1 if sort_direction.lower() == "desc" else 1

    # Query audit logs
    cursor = audit_collection.find(query_filter).sort(sort_field, sort_dir).skip(offset).limit(limit)
    audit_docs = await cursor.to_list(length=limit)

    # Format entries for response
    entries = []
    for doc in audit_docs:
        entry = {
            "id": str(doc.get("_id", "")),
            "timestamp": doc.get("timestamp").isoformat() if doc.get("timestamp") else None,
            "user_id": doc.get("user", {}).get("id"),
            "user_email": doc.get("user", {}).get("email"),
            "action": doc.get("action"),
            "resource": doc.get("resource", {}).get("type"),
            "resource_id": doc.get("resource", {}).get("id"),
            "details": doc.get("details", {}),
            "success": doc.get("success", True),
            "error_message": doc.get("error")
        }
        entries.append(entry)

    return {
        "entries": entries,
        "total": total_count,
        "offset": offset,
        "limit": limit,
        "has_more": offset + limit < total_count
    }


@router.get(
    "/audit/stats"
)
async def get_audit_stats(
    days: int = Query(7, ge=1, le=365),
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.view_audit"]))
):
    """Get audit statistics for the dashboard"""

    try:
        audit_collection = db.audit_logs

        # Calculate time ranges
        now = datetime.utcnow()
        last_24h = now - timedelta(hours=24)
        last_7d = now - timedelta(days=7)

        # Total entries
        total_entries = await audit_collection.count_documents({})

        # Success count
        success_count = await audit_collection.count_documents({"success": True})

        # Failed count
        failed_count = await audit_collection.count_documents({"success": False})

        # Partial count (if you have a partial status field)
        partial_count = await audit_collection.count_documents({"success": {"$exists": False}})

        # Unique users
        unique_users_pipeline = [
            {"$group": {"_id": "$user.id"}},
            {"$count": "unique_users"}
        ]
        unique_users_result = await audit_collection.aggregate(unique_users_pipeline).to_list(1)
        unique_users = unique_users_result[0]["unique_users"] if unique_users_result else 0

        # Unique actions
        unique_actions_pipeline = [
            {"$group": {"_id": "$action"}},
            {"$count": "unique_actions"}
        ]
        unique_actions_result = await audit_collection.aggregate(unique_actions_pipeline).to_list(1)
        unique_actions = unique_actions_result[0]["unique_actions"] if unique_actions_result else 0

        # Recent 24h
        recent_24h = await audit_collection.count_documents({
            "timestamp": {"$gte": last_24h}
        })

        # Recent 7 days
        recent_7d = await audit_collection.count_documents({
            "timestamp": {"$gte": last_7d}
        })

        # Calculate success rate
        success_rate = (success_count / total_entries * 100) if total_entries > 0 else 0

        # Top actions
        top_actions_pipeline = [
            {"$group": {"_id": "$action", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": 4},
            {"$project": {"action": "$_id", "count": 1, "_id": 0}}
        ]
        top_actions = await audit_collection.aggregate(top_actions_pipeline).to_list(4)

        # Activity by day
        activity_pipeline = [
            {"$match": {"timestamp": {"$gte": last_7d}}},
            {
                "$group": {
                    "_id": {
                        "$dateToString": {"format": "%Y-%m-%d", "date": "$timestamp"}
                    },
                    "count": {"$sum": 1}
                }
            },
            {"$sort": {"_id": -1}},
            {"$limit": 7},
            {"$project": {"date": "$_id", "count": 1, "_id": 0}}
        ]
        activity_by_day = await audit_collection.aggregate(activity_pipeline).to_list(7)

        return {
            "total_entries": total_entries,
            "success_rate": round(success_rate, 1),
            "failed_entries": failed_count,
            "success_count": success_count,
            "failed_count": failed_count,
            "partial_count": partial_count,
            "unique_users": unique_users,
            "unique_actions": unique_actions,
            "recent_24h": recent_24h,
            "recent_7d": recent_7d,
            "top_actions": top_actions,
            "activity_by_day": activity_by_day
        }
    except Exception as e:
        print(f"Error getting audit stats: {e}")
        import traceback
        traceback.print_exc()
        # Return zeros if there's an error
        return {
            "total_entries": 0,
            "success_rate": 0,
            "failed_entries": 0,
            "success_count": 0,
            "failed_count": 0,
            "partial_count": 0,
            "unique_users": 0,
            "unique_actions": 0,
            "recent_24h": 0,
            "recent_7d": 0,
            "top_actions": [],
            "activity_by_day": []
        }


@router.get(
    "/audit/filter-options"
)
async def get_audit_filter_options(
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.view_audit"]))
):
    """Get filter options for audit log (users, actions, resource types)"""

    try:
        # Get unique users that appear in audit logs
        users_collection = db["users"]
        users_cursor = users_collection.find(
            {"is_active": True},
            {"_id": 1, "email": 1, "full_name": 1}
        ).limit(100)

        users = []
        async for user in users_cursor:
            users.append({
                "id": str(user["_id"]),
                "name": user.get("full_name", user.get("email", "Unknown")),
                "email": user.get("email", "")
            })

        # Get actual unique actions and resource types from audit logs
        audit_collection = db["audit_logs"]

        # Get unique actions
        actions_pipeline = [
            {"$group": {"_id": "$action"}},
            {"$sort": {"_id": 1}}
        ]
        actions_cursor = audit_collection.aggregate(actions_pipeline)
        actions = []
        async for doc in actions_cursor:
            if doc["_id"]:  # Skip null values
                actions.append(doc["_id"])

        # Get unique resource types (handle both flat and nested structure)
        resources_pipeline = [
            {"$project": {
                "resource_type": {
                    "$cond": {
                        "if": {"$eq": [{"$type": "$resource"}, "object"]},
                        "then": "$resource.type",
                        "else": "$resource_type"
                    }
                }
            }},
            {"$group": {"_id": "$resource_type"}},
            {"$sort": {"_id": 1}}
        ]
        resources_cursor = audit_collection.aggregate(resources_pipeline)
        resource_types = []
        async for doc in resources_cursor:
            if doc["_id"]:  # Skip null values
                resource_types.append(doc["_id"])

        return {
            "users": users,
            "actions": actions,
            "resource_types": resource_types
        }

    except Exception as e:
        print(f"Error getting audit filter options: {e}")
        # Return mock data if there's an error
        return {
            "users": [
                {"id": "user1", "name": "Admin User", "email": "admin@example.com"},
                {"id": "user2", "name": "Test User", "email": "test@example.com"}
            ],
            "actions": [
                "create", "read", "update", "delete", "export", "import",
                "approve", "reject", "generate", "send", "manage"
            ],
            "resource_types": [
                "user", "student", "teacher", "class", "payment", "attendance",
                "grade", "behavior", "report", "branch", "system", "inventory"
            ]
        }


@router.get(
    "/audit/export"
)
async def export_audit_log(
    format: str = Query("csv", description="Export format (csv)"),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    action: Optional[str] = Query(None, description="Filter by action"),
    resource_type: Optional[str] = Query(None, description="Filter by resource type"),
    status: Optional[str] = Query(None, description="Filter by status"),
    date_from: Optional[str] = Query(None, description="Filter from date (ISO format)"),
    date_to: Optional[str] = Query(None, description="Filter to date (ISO format)"),
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["system.view_audit"]))
):
    """Export audit log data in CSV format"""
    try:
        # Build query filters
        query_filter = {}

        if user_id and user_id != "__all__":
            query_filter["user_id"] = user_id
        if action and action != "__all__":
            query_filter["action"] = action
        if resource_type and resource_type != "__all__":
            query_filter["resource_type"] = resource_type
        if status and status != "__all__":
            query_filter["status"] = status

        # Date filtering
        if date_from or date_to:
            date_filter = {}
            if date_from:
                try:
                    date_filter["$gte"] = datetime.fromisoformat(date_from.replace('Z', '+00:00'))
                except ValueError:
                    date_filter["$gte"] = datetime.fromisoformat(date_from)
            if date_to:
                try:
                    date_filter["$lte"] = datetime.fromisoformat(date_to.replace('Z', '+00:00'))
                except ValueError:
                    date_filter["$lte"] = datetime.fromisoformat(date_to)
            query_filter["timestamp"] = date_filter

        # Fetch audit entries
        audit_collection = db.audit_logs
        cursor = audit_collection.find(query_filter).sort("timestamp", -1)

        # Generate CSV content
        import csv
        import io

        output = io.StringIO()
        writer = csv.writer(output)

        # Write header
        headers = [
            "Timestamp", "User Name", "User Email", "Action", "Resource Type",
            "Resource Name", "Resource ID", "Status", "Error Message", "Changes"
        ]
        writer.writerow(headers)

        # Write data rows
        async for entry in cursor:
            changes_str = ""
            if entry.get("changes"):
                changes_str = str(entry["changes"])

            row = [
                entry.get("timestamp", "").isoformat() if entry.get("timestamp") else "",
                entry.get("user_name", ""),
                entry.get("user_email", ""),
                entry.get("action", ""),
                entry.get("resource_type", ""),
                entry.get("resource_name", ""),
                entry.get("resource_id", ""),
                entry.get("status", ""),
                entry.get("error_message", ""),
                changes_str
            ]
            writer.writerow(row)

        # Prepare response
        csv_content = output.getvalue()
        output.close()

        # Return as streaming response
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename=audit-log-{datetime.now().strftime('%Y-%m-%d')}.csv"
            }
        )

    except Exception as e:
        print(f"Error exporting audit log: {e}")
        raise HTTPException(status_code=500, detail=str(e))