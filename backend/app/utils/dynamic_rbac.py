"""
Dynamic RBAC utilities and decorators for FastAPI
"""
from functools import wraps
from typing import Optional, List, Callable, Any
from fastapi import HTTPException, Depends, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import logging
import jwt

from ..services.rbac_service import RBACService
from .auth import decode_access_token
from ..db import get_db

logger = logging.getLogger(__name__)

security = HTTPBearer()


def expand_manage_permissions(permissions: List[str]) -> set:
    """
    Expand .manage permissions to include all related permissions for that resource.

    For example:
    - student.manage → student.create, student.read, student.update, student.delete,
                       student.export, student.import, student.approve, student.view_all,
                       student.view_own, student.view_branch
    - notification.manage → notification.create, notification.read, notification.analytics.view,
                           notification.template.view, notification.template.create, etc.

    Args:
        permissions: List of permission strings

    Returns:
        Set of expanded permissions including the original permissions
    """
    expanded = set(permissions)

    # Define all possible actions for each resource type
    common_actions = ['create', 'read', 'update', 'delete', 'export', 'import']
    extended_actions = ['approve', 'reject', 'generate', 'send']
    view_scopes = ['view_all', 'view_own', 'view_branch']

    # Special sub-resource actions (for resources with nested features)
    special_actions = [
        'analytics.view', 'analytics.create', 'analytics.manage',
        'template.view', 'template.create', 'template.update', 'template.delete',
        'schedule.view', 'schedule.create', 'schedule.update', 'schedule.delete'
    ]

    for permission in permissions:
        if '.manage' in permission:
            # Extract resource name (e.g., 'student' from 'student.manage')
            resource = permission.split('.')[0]

            # Add all common CRUD operations
            for action in common_actions:
                expanded.add(f"{resource}.{action}")

            # Add extended actions (these may not exist for all resources, but that's ok)
            for action in extended_actions:
                expanded.add(f"{resource}.{action}")

            # Add view scopes
            for scope in view_scopes:
                expanded.add(f"{resource}.{scope}")

            # Add special sub-resource actions
            for action in special_actions:
                expanded.add(f"{resource}.{action}")

            # Keep the original .manage permission
            expanded.add(permission)

    return expanded


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    """Get the current authenticated user from JWT token"""
    try:
        if not credentials or not credentials.credentials:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authorization header missing or invalid",
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = credentials.credentials

        # Validate token format
        if not token or len(token) < 10:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token format",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            payload = decode_access_token(token)
            if not payload:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid authentication token",
                    headers={"WWW-Authenticate": "Bearer"},
                )

            # Ensure payload has required fields
            if not payload.get('sub') and not payload.get('user_id') and not payload.get('id'):
                logger.error(f"Token payload missing user identifier: {list(payload.keys())}")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token payload",
                    headers={"WWW-Authenticate": "Bearer"},
                )

            return payload

        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has expired",
                headers={"WWW-Authenticate": "Bearer"},
            )
        except jwt.InvalidTokenError as e:
            logger.error(f"JWT validation error: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )

    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        logger.error(f"Unexpected token validation error: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")

        # Return 401 for any unexpected errors
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user_permissions(
    request: Request,
    current_user: dict = Depends(get_current_user),
    db = Depends(get_db)
) -> dict:
    """Get current user with permissions loaded"""
    try:
        rbac_service = RBACService(db)

        # Get branch_id from request if available
        branch_id = None
        if hasattr(request.state, 'branch_id'):
            branch_id = request.state.branch_id
        elif 'branch_id' in current_user:
            branch_id = current_user['branch_id']

        # Get user permissions
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Try to get user_id from various possible fields
        user_id = current_user.get('user_id') or current_user.get('sub') or current_user.get('id')

        if not user_id:
            logger.error(f"User ID not found in token. Available keys: {list(current_user.keys())}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token: user ID missing",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            permissions_response = await rbac_service.get_user_permissions(
                user_id=user_id,
                branch_id=branch_id,
                use_cache=True
            )

            # Expand .manage permissions to include all related permissions
            expanded_permissions = expand_manage_permissions(permissions_response.permissions)

            # Add permissions to user object
            current_user['permissions'] = list(expanded_permissions)
            current_user['original_permissions'] = permissions_response.permissions  # Keep original for reference
            current_user['roles'] = permissions_response.roles
            # Ensure user_id is set consistently
            current_user['user_id'] = user_id

            return current_user

        except HTTPException:
            # Re-raise HTTP exceptions as-is
            raise
        except Exception as e:
            logger.error(f"Failed to load user permissions for user_id {user_id}: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")

            # Still return the user but with empty permissions
            # This allows the request to proceed but with no permissions
            current_user['permissions'] = []
            current_user['roles'] = []
            current_user['user_id'] = user_id
            return current_user

    except HTTPException:
        # Re-raise HTTP exceptions to preserve status codes
        raise
    except Exception as e:
        # Catch any unexpected errors and return proper authentication error
        logger.error(f"Unexpected error in get_current_user_permissions: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")

        # Return 401 for any unexpected errors to avoid 500s
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication error occurred",
            headers={"WWW-Authenticate": "Bearer"},
        )


class PermissionChecker:
    """Dependency class for checking permissions"""

    def __init__(
        self,
        permissions: Optional[List[str]] = None,
        any_permission: bool = False,
        branch_specific: bool = False
    ):
        self.permissions = permissions or []
        self.any_permission = any_permission  # If True, user needs ANY of the permissions
        self.branch_specific = branch_specific

    async def __call__(
        self,
        request: Request,
        current_user: dict = Depends(get_current_user_permissions)
    ) -> dict:
        """Check if user has required permissions"""
        if not self.permissions:
            return current_user

        user_permissions = set(current_user.get('permissions', []))
        required_permissions = set(self.permissions)

        # Check permissions
        if self.any_permission:
            # User needs at least one of the permissions
            if not user_permissions.intersection(required_permissions):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Missing required permissions. Need one of: {', '.join(self.permissions)}"
                )
        else:
            # User needs all permissions
            missing = required_permissions - user_permissions
            if missing:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Missing required permissions: {', '.join(missing)}"
                )

        # Check branch context if required
        if self.branch_specific:
            if not current_user.get('branch_id'):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Branch context required for this operation"
                )

        return current_user


def require_permission(
    permissions: Optional[List[str]] = None,
    any_permission: bool = False,
    branch_specific: bool = False
):
    """
    Decorator for protecting routes with permission requirements

    Usage:
        @router.get("/protected")
        @require_permission(["user.read"])
        async def protected_route(current_user = Depends(get_current_user_permissions)):
            return {"message": "Access granted"}
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # The actual permission checking is done via FastAPI dependencies
            # This wrapper is mainly for documentation and potential additional logic
            return await func(*args, **kwargs)

        # Add dependency to function for FastAPI
        if not hasattr(wrapper, '__dependencies__'):
            wrapper.__dependencies__ = []

        wrapper.__dependencies__.append(
            Depends(PermissionChecker(
                permissions=permissions,
                any_permission=any_permission,
                branch_specific=branch_specific
            ))
        )

        return wrapper
    return decorator


class RoleChecker:
    """Dependency class for checking roles"""

    def __init__(
        self,
        roles: Optional[List[str]] = None,
        any_role: bool = False
    ):
        self.roles = roles or []
        self.any_role = any_role

    async def __call__(
        self,
        current_user: dict = Depends(get_current_user_permissions)
    ) -> dict:
        """Check if user has required roles"""
        if not self.roles:
            return current_user

        user_roles = set([r['name'] for r in current_user.get('roles', [])])
        required_roles = set(self.roles)

        if self.any_role:
            # User needs at least one of the roles
            if not user_roles.intersection(required_roles):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Missing required role. Need one of: {', '.join(self.roles)}"
                )
        else:
            # User needs all roles
            missing = required_roles - user_roles
            if missing:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Missing required roles: {', '.join(missing)}"
                )

        return current_user


def require_role(
    roles: Optional[List[str]] = None,
    any_role: bool = False
):
    """
    Decorator for protecting routes with role requirements

    Usage:
        @router.get("/admin")
        @require_role(["super_admin", "branch_admin"], any_role=True)
        async def admin_route(current_user = Depends(get_current_user_permissions)):
            return {"message": "Admin access granted"}
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            return await func(*args, **kwargs)

        if not hasattr(wrapper, '__dependencies__'):
            wrapper.__dependencies__ = []

        wrapper.__dependencies__.append(
            Depends(RoleChecker(
                roles=roles,
                any_role=any_role
            ))
        )

        return wrapper
    return decorator


# Utility functions for common permission checks

async def can_access_branch(
    user: dict,
    branch_id: str,
    db = Depends(get_db)
) -> bool:
    """Check if user can access a specific branch"""
    rbac_service = RBACService(db)

    # Super admins can access all branches
    user_roles = set([r['name'] for r in user.get('roles', [])])
    if 'superadmin' in user_roles or 'super_admin' in user_roles:
        return True

    # Check if user has branch-specific role
    user_branch_id = user.get('branch_id')
    if user_branch_id == branch_id:
        return True

    # Check if user has specific permission for cross-branch access
    return await rbac_service.check_permission(
        user_id=user['user_id'],
        permission='branch.view_all',
        branch_id=branch_id
    )


async def can_modify_user(
    current_user: dict,
    target_user_id: str,
    db = Depends(get_db)
) -> bool:
    """Check if current user can modify another user"""
    rbac_service = RBACService(db)

    # Users can modify themselves
    if current_user['user_id'] == target_user_id:
        return await rbac_service.check_permission(
            user_id=current_user['user_id'],
            permission='user.update_own'
        )

    # Check permission to modify others
    return await rbac_service.check_permission(
        user_id=current_user['user_id'],
        permission='user.update'
    )


# Branch-aware permission checker for branch-aware routers

class BranchAwarePermissionChecker:
    """
    Specialized permission checker for branch-aware routers.
    Simplifies permission checking for CRUD operations on branch-filtered resources.

    Usage:
        @router.post("/")
        async def create_item(
            item: ItemCreate,
            current_user: dict = Depends(BranchAwarePermissionChecker("subject", "create"))
        ):
            # Create subject...
    """

    def __init__(
        self,
        resource: str,
        action: str,
        require_branch: bool = True
    ):
        """
        Initialize branch-aware permission checker.

        Args:
            resource: Resource type (e.g., "subject", "calendar", "timetable")
            action: Action to perform (e.g., "create", "read", "update", "delete")
            require_branch: Whether branch context is required (default: True)
        """
        self.resource = resource
        self.action = action
        self.require_branch = require_branch

        # Build permission strings
        # Try both specific action and .manage permission
        self.permissions = [
            f"{resource}.{action}",  # Specific permission (e.g., "subject.create")
            f"{resource}.manage"     # Manage permission (grants all CRUD)
        ]

    async def __call__(
        self,
        request: Request,
        current_user: dict = Depends(get_current_user_permissions)
    ) -> dict:
        """Check if user has required permissions for the branch-aware operation"""

        # Check branch context if required
        if self.require_branch:
            user_branch_id = current_user.get('branch_id')
            if not user_branch_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Branch context required for this operation"
                )

        # Check if user has any of the required permissions
        user_permissions = set(current_user.get('permissions', []))
        required_permissions = set(self.permissions)

        # User needs at least one of: specific permission OR .manage permission
        if not user_permissions.intersection(required_permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {self.resource}.{self.action} or {self.resource}.manage"
            )

        return current_user


# Resource-specific permission checkers

class ResourcePermissionChecker:
    """Base class for resource-specific permission checking"""

    def __init__(
        self,
        resource_type: str,
        action: str,
        owner_field: Optional[str] = None
    ):
        self.resource_type = resource_type
        self.action = action
        self.owner_field = owner_field

    async def check_permission(
        self,
        current_user: dict,
        resource: Optional[dict] = None,
        db = Depends(get_db)
    ) -> bool:
        """Check if user has permission for the resource action"""
        rbac_service = RBACService(db)

        # Build permission string
        permission = f"{self.resource_type}.{self.action}"

        # Check if user has the permission
        has_permission = await rbac_service.check_permission(
            user_id=current_user['user_id'],
            permission=permission,
            branch_id=current_user.get('branch_id')
        )

        if has_permission:
            return True

        # Check ownership-based permission if applicable
        if self.owner_field and resource:
            owner_id = resource.get(self.owner_field)
            if owner_id == current_user['user_id']:
                own_permission = f"{self.resource_type}.{self.action}_own"
                return await rbac_service.check_permission(
                    user_id=current_user['user_id'],
                    permission=own_permission,
                    branch_id=current_user.get('branch_id')
                )

        return False


# Migration helper

async def migrate_static_to_dynamic(db):
    """Migrate from static RBAC to dynamic RBAC"""
    logger.info("Starting RBAC migration from static to dynamic...")

    rbac_service = RBACService(db)

    # Initialize indexes
    await rbac_service.initialize_indexes()

    # Initialize default roles and permissions
    await rbac_service.initialize_default_roles()

    # Migrate existing user roles
    users_collection = db.users
    user_roles_collection = db.user_roles

    async for user in users_collection.find():
        if 'role' in user:
            # Find role by name
            role = await rbac_service.get_role_by_name(user['role'])
            if role:
                # Check if already assigned
                existing = await user_roles_collection.find_one({
                    "user_id": str(user['_id']),
                    "role_id": role.id,
                    "is_active": True
                })

                if not existing:
                    # Assign role to user
                    await user_roles_collection.insert_one({
                        "user_id": str(user['_id']),
                        "role_id": role.id,
                        "branch_id": user.get('branch_id'),
                        "granted_by": "system",
                        "granted_at": user.get('created_at'),
                        "is_active": True
                    })

                    logger.info(f"Migrated role {user['role']} for user {user['_id']}")

    logger.info("RBAC migration completed successfully")