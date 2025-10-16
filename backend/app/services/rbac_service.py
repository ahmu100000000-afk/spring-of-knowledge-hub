"""
Dynamic RBAC service for managing roles and permissions
"""
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Set
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
import logging
from fastapi import HTTPException, status

from ..models.rbac import (
    PermissionModel, RoleModel, UserRoleModel, PermissionCacheModel,
    ResourceType, ActionType, CreatePermissionRequest, CreateRoleRequest,
    AssignRoleRequest, UserPermissionsResponse
)

logger = logging.getLogger(__name__)


class RBACService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.permissions_collection = db.permissions
        self.roles_collection = db.roles
        self.user_roles_collection = db.user_role_assignments  # Fixed: use correct collection name
        self.cache_collection = db.permission_cache
        self.cache_ttl = 3600  # 1 hour cache TTL

    async def initialize_indexes(self):
        """Create necessary indexes for optimal performance"""
        # Permissions indexes
        await self.permissions_collection.create_index([("name", 1)], unique=True)
        await self.permissions_collection.create_index([("resource", 1), ("action", 1)])
        await self.permissions_collection.create_index([("is_active", 1)])

        # Roles indexes
        await self.roles_collection.create_index([("name", 1)], unique=True)
        await self.roles_collection.create_index([("is_active", 1)])
        await self.roles_collection.create_index([("is_system", 1)])

        # User roles indexes
        await self.user_roles_collection.create_index([("user_id", 1), ("is_active", 1)])
        await self.user_roles_collection.create_index([("role_id", 1)])
        await self.user_roles_collection.create_index([("branch_id", 1)])
        await self.user_roles_collection.create_index([("expires_at", 1)])

        # Cache indexes
        await self.cache_collection.create_index([("user_id", 1), ("branch_id", 1)])
        await self.cache_collection.create_index([("expires_at", 1)], expireAfterSeconds=0)

    # Permission Management

    async def create_permission(self, request: CreatePermissionRequest) -> PermissionModel:
        """Create a new permission"""
        # Check if permission already exists
        existing = await self.permissions_collection.find_one({"name": request.name})
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Permission with name '{request.name}' already exists"
            )

        permission = PermissionModel(
            name=request.name,
            resource=request.resource,
            action=request.action,
            description=request.description,
            context=request.context or {}
        )

        permission_dict = permission.dict(by_alias=True, exclude={'id'})
        result = await self.permissions_collection.insert_one(permission_dict)
        permission.id = str(result.inserted_id)

        # Invalidate cache for all users
        await self.invalidate_all_cache()

        return permission

    async def get_permission(self, permission_id: str) -> Optional[PermissionModel]:
        """Get a permission by ID"""
        doc = await self.permissions_collection.find_one({"_id": ObjectId(permission_id)})
        if doc:
            doc['id'] = str(doc['_id'])
            del doc['_id']
            return PermissionModel(**doc)
        return None

    async def list_permissions(
        self,
        resource: Optional[ResourceType] = None,
        action: Optional[ActionType] = None,
        is_active: bool = True
    ) -> List[PermissionModel]:
        """List permissions with optional filters"""
        query = {"is_active": is_active}
        if resource:
            query["resource"] = resource
        if action:
            query["action"] = action

        cursor = self.permissions_collection.find(query)
        permissions = []
        async for doc in cursor:
            # Convert ObjectId to string for Pydantic
            if '_id' in doc:
                doc['id'] = str(doc['_id'])
                del doc['_id']
            permissions.append(PermissionModel(**doc))

        return permissions

    async def update_permission(self, permission_id: str, updates: Dict[str, Any]) -> PermissionModel:
        """Update a permission"""
        updates["updated_at"] = datetime.utcnow()

        result = await self.permissions_collection.update_one(
            {"_id": ObjectId(permission_id)},
            {"$set": updates}
        )

        if result.matched_count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Permission with ID '{permission_id}' not found"
            )

        # Invalidate cache
        await self.invalidate_all_cache()

        return await self.get_permission(permission_id)

    async def delete_permission(self, permission_id: str):
        """Soft delete a permission"""
        await self.update_permission(permission_id, {"is_active": False})

    # Role Management

    async def create_role(self, request: CreateRoleRequest) -> RoleModel:
        """Create a new role"""
        # Check if role already exists
        existing = await self.roles_collection.find_one({"name": request.name})
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Role with name '{request.name}' already exists"
            )

        role = RoleModel(
            name=request.name,
            display_name=request.display_name,
            description=request.description,
            permissions=request.permissions,
            inherits_from=request.inherits_from or [],
            branch_specific=request.branch_specific,
            priority=request.priority
        )

        role_dict = role.dict(by_alias=True, exclude={'id'})
        result = await self.roles_collection.insert_one(role_dict)
        role.id = str(result.inserted_id)

        # Invalidate cache for users with this role
        await self.invalidate_role_cache(role.name)

        return role

    async def get_role(self, role_id: str) -> Optional[RoleModel]:
        """Get a role by ID or name"""
        # Try to find by name first (for roles like "superadmin", "teacher", etc.)
        doc = await self.roles_collection.find_one({"name": role_id})

        # If not found by name, try by ObjectId
        if not doc:
            try:
                doc = await self.roles_collection.find_one({"_id": ObjectId(role_id)})
            except:
                # Invalid ObjectId, return None
                return None

        if doc:
            doc['id'] = str(doc['_id'])
            del doc['_id']
            # Convert permission ObjectIds to strings
            if 'permissions' in doc and doc['permissions']:
                doc['permissions'] = [str(p) if isinstance(p, ObjectId) else p for p in doc['permissions']]
            # Convert inherits_from ObjectIds to strings
            if 'inherits_from' in doc and doc['inherits_from']:
                doc['inherits_from'] = [str(r) if isinstance(r, ObjectId) else r for r in doc['inherits_from']]
            return RoleModel(**doc)
        return None

    async def get_role_by_name(self, role_name: str) -> Optional[RoleModel]:
        """Get a role by name"""
        doc = await self.roles_collection.find_one({"name": role_name})
        if doc:
            doc['id'] = str(doc['_id'])
            del doc['_id']
            # Convert permission ObjectIds to strings
            if 'permissions' in doc and doc['permissions']:
                doc['permissions'] = [str(p) if isinstance(p, ObjectId) else p for p in doc['permissions']]
            # Convert inherits_from ObjectIds to strings
            if 'inherits_from' in doc and doc['inherits_from']:
                doc['inherits_from'] = [str(r) if isinstance(r, ObjectId) else r for r in doc['inherits_from']]
            return RoleModel(**doc)
        return None

    async def list_roles(
        self,
        is_active: bool = True,
        branch_specific: Optional[bool] = None
    ) -> List[RoleModel]:
        """List roles with optional filters"""
        query = {"is_active": is_active}
        if branch_specific is not None:
            query["branch_specific"] = branch_specific

        cursor = self.roles_collection.find(query).sort("priority", -1)
        roles = []
        async for doc in cursor:
            # Convert ObjectId to string for Pydantic
            if '_id' in doc:
                doc['id'] = str(doc['_id'])
                del doc['_id']
            # Convert permission ObjectIds to strings
            if 'permissions' in doc and doc['permissions']:
                doc['permissions'] = [str(p) if isinstance(p, ObjectId) else p for p in doc['permissions']]
            # Convert inherits_from ObjectIds to strings
            if 'inherits_from' in doc and doc['inherits_from']:
                doc['inherits_from'] = [str(r) if isinstance(r, ObjectId) else r for r in doc['inherits_from']]
            roles.append(RoleModel(**doc))

        return roles

    async def list_roles_with_permissions(
        self,
        is_active: bool = True,
        branch_specific: Optional[bool] = None
    ):
        """List roles with expanded permission details"""
        from ..models.rbac import RoleWithPermissionsModel, PermissionModel

        query = {"is_active": is_active}
        if branch_specific is not None:
            query["branch_specific"] = branch_specific

        cursor = self.roles_collection.find(query).sort("priority", -1)
        roles = []
        async for doc in cursor:
            # Convert ObjectId to string for Pydantic
            if '_id' in doc:
                doc['id'] = str(doc['_id'])
                del doc['_id']

            # Expand permissions - fetch full permission details
            expanded_permissions = []
            if 'permissions' in doc and doc['permissions']:
                # Separate ObjectIds and permission names
                permission_ids = []
                permission_names = []

                for p in doc['permissions']:
                    if isinstance(p, ObjectId):
                        permission_ids.append(p)
                    elif isinstance(p, str):
                        # Try to create ObjectId - if it fails, it's a permission name
                        try:
                            permission_ids.append(ObjectId(p))
                        except:
                            # It's a permission name
                            permission_names.append(p)

                # Fetch permissions by ID
                if permission_ids:
                    perm_cursor = self.permissions_collection.find({"_id": {"$in": permission_ids}})
                    async for perm_doc in perm_cursor:
                        perm_doc['id'] = str(perm_doc['_id'])
                        del perm_doc['_id']
                        expanded_permissions.append(PermissionModel(**perm_doc))

                # Fetch permissions by name
                if permission_names:
                    perm_cursor = self.permissions_collection.find({"name": {"$in": permission_names}})
                    async for perm_doc in perm_cursor:
                        perm_doc['id'] = str(perm_doc['_id'])
                        del perm_doc['_id']
                        expanded_permissions.append(PermissionModel(**perm_doc))

            doc['permissions'] = expanded_permissions
            roles.append(RoleWithPermissionsModel(**doc))

        return roles

    async def update_role(self, role_id: str, updates: Dict[str, Any], current_user_role: Optional[str] = None) -> RoleModel:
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

        updates["updated_at"] = datetime.utcnow()

        result = await self.roles_collection.update_one(
            {"_id": ObjectId(role_id)},
            {"$set": updates}
        )

        if result.matched_count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Role with ID '{role_id}' not found"
            )

        # Invalidate cache for users with this role
        role = await self.get_role(role_id)
        if role:
            await self.invalidate_role_cache(role.name)

        return role

    async def delete_role(self, role_id: str, current_user_role: Optional[str] = None):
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

    # User Role Assignment

    async def assign_role(self, request: AssignRoleRequest) -> UserRoleModel:
        """Assign a role to a user"""
        # Check if role exists
        role = await self.get_role(request.role_id)
        if not role:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Role with ID '{request.role_id}' not found"
            )

        # Check if assignment already exists
        existing = await self.user_roles_collection.find_one({
            "user_id": request.user_id,
            "role_id": request.role_id,
            "branch_id": request.branch_id,
            "is_active": True
        })

        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Role already assigned to user"
            )

        user_role = UserRoleModel(
            user_id=request.user_id,
            role_id=request.role_id,
            branch_id=request.branch_id,
            granted_by=request.user_id,  # This should be the current user
            expires_at=request.expires_at,
            context=request.context or {}
        )

        user_role_dict = user_role.dict(by_alias=True, exclude={'id'})
        result = await self.user_roles_collection.insert_one(user_role_dict)
        user_role.id = str(result.inserted_id)

        # If this is a branch-specific role and a branch_id is provided,
        # update the user's branch_id in the users collection
        if role.branch_specific and request.branch_id:
            users_collection = self.db.users
            update_result = await users_collection.update_one(
                {"_id": ObjectId(request.user_id)},
                {
                    "$set": {
                        "branch_id": request.branch_id,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            if update_result.modified_count > 0:
                logger.info(f"Updated user {request.user_id} branch_id to {request.branch_id}")

        # Invalidate user's cache
        await self.invalidate_user_cache(request.user_id, request.branch_id)

        return user_role

    async def revoke_role(self, user_id: str, role_id: str, branch_id: Optional[str] = None):
        """Permanently delete a role assignment from a user"""
        # Check if the role being revoked is branch-specific
        role = await self.get_role(role_id)

        query = {
            "user_id": user_id,
            "role_id": role_id
        }
        if branch_id:
            query["branch_id"] = branch_id

        # Delete the role assignment (don't just mark inactive)
        result = await self.user_roles_collection.delete_many(query)

        if result.deleted_count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Role assignment not found"
            )

        # If we revoked a branch-specific role, check if user still has any branch-specific roles
        if role and role.branch_specific:
            # Get remaining active roles for this user
            remaining_roles = await self.get_user_roles(user_id)

            # Check if any remaining roles are branch-specific
            has_branch_role = False
            for user_role in remaining_roles:
                remaining_role = await self.get_role(user_role.role_id)
                if remaining_role and remaining_role.branch_specific:
                    has_branch_role = True
                    break

            # If no branch-specific roles remain, clear the user's branch_id
            if not has_branch_role:
                users_collection = self.db.users
                update_result = await users_collection.update_one(
                    {"_id": ObjectId(user_id)},
                    {
                        "$set": {
                            "branch_id": None,
                            "updated_at": datetime.utcnow()
                        }
                    }
                )
                if update_result.modified_count > 0:
                    logger.info(f"Cleared branch_id for user {user_id} (no branch-specific roles remaining)")

        # Invalidate user's cache
        await self.invalidate_user_cache(user_id, branch_id)

    async def get_user_roles(
        self,
        user_id: str,
        branch_id: Optional[str] = None,
        include_inactive: bool = False
    ) -> List[UserRoleModel]:
        """Get all roles for a user (optionally including inactive ones)"""
        # Handle both string and ObjectId formats for user_id
        try:
            user_object_id = ObjectId(user_id)
        except:
            user_object_id = user_id

        # Query for both string and ObjectId user_id to handle different storage formats
        query = {
            "$or": [
                {"user_id": user_id},  # String format
                {"user_id": user_object_id}  # ObjectId format
            ]
        }

        # Only filter by is_active if we don't want inactive roles
        if not include_inactive:
            query["is_active"] = True

        # Filter by expiration only if not including inactive
        if not include_inactive:
            query["$and"] = [
                {
                    "$or": [
                        {"expires_at": None},
                        {"expires_at": {"$gt": datetime.utcnow()}}
                    ]
                }
            ]

        if branch_id:
            # Get both branch-specific and non-branch-specific roles
            query["$and"] = [
                {
                    "$or": [
                        {"branch_id": None},
                        {"branch_id": branch_id}
                    ]
                }
            ]
        else:
            # If no branch_id specified, get all roles (global and branch-specific)
            pass

        cursor = self.user_roles_collection.find(query)
        user_roles = []
        async for doc in cursor:
            # Convert ObjectId to string for Pydantic
            if '_id' in doc:
                doc['id'] = str(doc['_id'])
                del doc['_id']
            # Convert user_id, role_id, and branch_id ObjectIds to strings
            if 'user_id' in doc:
                doc['user_id'] = str(doc['user_id'])
            if 'role_id' in doc:
                doc['role_id'] = str(doc['role_id'])
            if 'branch_id' in doc and doc['branch_id'] is not None:
                doc['branch_id'] = str(doc['branch_id'])
            # Handle field name mapping: assigned_by/assigned_at -> granted_by/granted_at
            if 'assigned_by' in doc:
                doc['granted_by'] = str(doc['assigned_by'])
                del doc['assigned_by']
            elif 'granted_by' in doc:
                # Convert granted_by ObjectId to string if it exists
                doc['granted_by'] = str(doc['granted_by'])
            else:
                # If neither assigned_by nor granted_by exists, use user_id as fallback
                doc['granted_by'] = doc['user_id']

            if 'assigned_at' in doc:
                doc['granted_at'] = doc['assigned_at']
                del doc['assigned_at']
            user_roles.append(UserRoleModel(**doc))

        return user_roles

    # Permission Computation

    async def get_user_permissions(
        self,
        user_id: str,
        branch_id: Optional[str] = None,
        use_cache: bool = True
    ) -> UserPermissionsResponse:
        """
        Get all permissions for a user.

        This method includes a fallback mechanism that automatically creates role assignments
        when they don't exist by reading the 'role' field from the users collection.

        This ensures permissions work correctly even if user_role_assignments collection
        hasn't been populated yet.
        """
        # Check cache first
        if use_cache:
            cached = await self._get_cached_permissions(user_id, branch_id)
            if cached:
                return cached

        # Compute permissions
        user_roles = await self.get_user_roles(user_id, branch_id)

        # FALLBACK: If no role assignments exist, check users.role field and auto-create assignment
        if not user_roles:
            logger.info(f"No role assignments found for user {user_id}, checking users.role field...")

            try:
                # Get user document from users collection
                users_collection = self.db.users
                user_doc = await users_collection.find_one({"_id": ObjectId(user_id)})

                if user_doc and 'role' in user_doc and user_doc['role']:
                    user_role_name = user_doc['role']
                    logger.info(f"Found role '{user_role_name}' in users collection for user {user_id}")

                    # Get the role document
                    role_doc = await self.get_role_by_name(user_role_name)

                    if role_doc:
                        logger.info(f"Creating role assignment for user {user_id} → role '{user_role_name}'")

                        # Auto-create role assignment
                        assignment = {
                            "user_id": user_id,
                            "role_id": str(role_doc.id),
                            "branch_id": user_doc.get('branch_id'),
                            "granted_by": "system_auto_migration",
                            "granted_at": user_doc.get('created_at') or datetime.utcnow(),
                            "is_active": True,
                            "context": {
                                "auto_created": True,
                                "created_at": datetime.utcnow().isoformat(),
                                "source": "users.role_fallback",
                                "reason": "No role assignment existed, auto-created from users.role field"
                            }
                        }

                        await self.user_roles_collection.insert_one(assignment)
                        logger.info(f"✅ Auto-created role assignment for user {user_id}")

                        # Retry getting user roles now that we've created the assignment
                        user_roles = await self.get_user_roles(user_id, branch_id)
                    else:
                        logger.warning(f"Role '{user_role_name}' not found in roles collection for user {user_id}")
                else:
                    logger.warning(f"User {user_id} has no 'role' field in users collection")

            except Exception as e:
                logger.error(f"Error in fallback role assignment creation for user {user_id}: {e}")
                import traceback
                logger.error(traceback.format_exc())

        all_permissions = set()
        role_details = []

        for user_role in user_roles:
            role = await self.get_role(user_role.role_id)
            if not role or not role.is_active:
                continue

            role_details.append({
                "name": role.name,
                "display_name": role.display_name,
                "branch_specific": role.branch_specific,
                "branch_id": user_role.branch_id
            })

            # Get permissions from this role and inherited roles
            role_permissions = await self._get_role_permissions_recursive(role)
            all_permissions.update(role_permissions)

        # Convert set to list for response
        response = UserPermissionsResponse(
            user_id=user_id,
            roles=role_details,
            permissions=list(all_permissions),
            branch_id=branch_id,
            cached=False,
            computed_at=datetime.utcnow()
        )

        # Cache the results
        if use_cache:
            await self._cache_permissions(response)

        return response

    async def _get_role_permissions_recursive(self, role: RoleModel) -> Set[str]:
        """Recursively get all permissions for a role including inherited roles"""
        permissions = set()

        # Resolve permission IDs or names to permission names
        for perm_ref in role.permissions:
            # Handle both ObjectId and permission name formats
            try:
                # Try to parse as ObjectId first
                try:
                    if isinstance(perm_ref, str) and len(perm_ref) == 24:
                        # Looks like an ObjectId string
                        perm_obj_id = ObjectId(perm_ref)
                        perm = await self.permissions_collection.find_one({"_id": perm_obj_id})
                    else:
                        # Treat as permission name
                        perm = await self.permissions_collection.find_one({"name": perm_ref})
                except:
                    # If ObjectId parsing fails, treat as permission name
                    perm = await self.permissions_collection.find_one({"name": perm_ref})

                if perm and perm.get('is_active', True):
                    permissions.add(perm['name'])
            except Exception as e:
                print(f"Error resolving permission {perm_ref}: {e}")
                continue

        # Add permissions from inherited roles
        for inherited_role_name in role.inherits_from or []:
            inherited_role = await self.get_role_by_name(inherited_role_name)
            if inherited_role and inherited_role.is_active:
                inherited_perms = await self._get_role_permissions_recursive(inherited_role)
                permissions.update(inherited_perms)

        return permissions

    async def check_permission(
        self,
        user_id: str,
        permission: str,
        branch_id: Optional[str] = None
    ) -> bool:
        """Check if a user has a specific permission (with .manage expansion)"""
        from ..utils.dynamic_rbac import expand_manage_permissions

        user_perms = await self.get_user_permissions(user_id, branch_id)

        # Expand .manage permissions to include all related CRUD operations
        expanded_perms = expand_manage_permissions(user_perms.permissions)

        return permission in expanded_perms

    # Cache Management

    async def _get_cached_permissions(
        self,
        user_id: str,
        branch_id: Optional[str] = None
    ) -> Optional[UserPermissionsResponse]:
        """Get cached permissions for a user"""
        query = {
            "user_id": user_id,
            "branch_id": branch_id,
            "expires_at": {"$gt": datetime.utcnow()}
        }

        doc = await self.cache_collection.find_one(query)
        if doc:
            return UserPermissionsResponse(
                user_id=doc["user_id"],
                roles=doc.get("roles", []),
                permissions=doc["permissions"],
                branch_id=doc.get("branch_id"),
                cached=True,
                computed_at=doc["computed_at"]
            )

        return None

    async def _cache_permissions(self, response: UserPermissionsResponse):
        """Cache computed permissions"""
        cache_doc = {
            "user_id": response.user_id,
            "branch_id": response.branch_id,
            "permissions": response.permissions,
            "roles": response.roles,
            "computed_at": response.computed_at,
            "expires_at": datetime.utcnow() + timedelta(seconds=self.cache_ttl)
        }

        # Upsert cache entry
        await self.cache_collection.replace_one(
            {
                "user_id": response.user_id,
                "branch_id": response.branch_id
            },
            cache_doc,
            upsert=True
        )

    async def invalidate_user_cache(self, user_id: str, branch_id: Optional[str] = None):
        """Invalidate cache for a specific user"""
        query = {"user_id": user_id}
        if branch_id is not None:
            query["branch_id"] = branch_id

        await self.cache_collection.delete_many(query)

    async def invalidate_role_cache(self, role_name: str):
        """Invalidate cache for all users with a specific role"""
        # Find all users with this role
        role = await self.get_role_by_name(role_name)
        if not role:
            return

        cursor = self.user_roles_collection.find({
            "role_id": role.id,
            "is_active": True
        })

        async for user_role in cursor:
            await self.invalidate_user_cache(
                user_role["user_id"],
                user_role.get("branch_id")
            )

    async def invalidate_all_cache(self):
        """Invalidate all permission cache"""
        await self.cache_collection.delete_many({})

    # Initialize default roles and permissions

    async def initialize_default_roles(self):
        """Initialize default system roles and permissions"""
        # This will be called during migration from static to dynamic RBAC
        logger.info("Initializing default roles and permissions...")

        # Create default permissions based on existing static permissions
        default_permissions = [
            # User management
            ("user.create", ResourceType.USER, ActionType.CREATE, "Create new users"),
            ("user.read", ResourceType.USER, ActionType.READ, "View user information"),
            ("user.update", ResourceType.USER, ActionType.UPDATE, "Update user information"),
            ("user.delete", ResourceType.USER, ActionType.DELETE, "Delete users"),
            ("user.manage", ResourceType.USER, ActionType.MANAGE, "Manage user roles"),

            # Student management
            ("student.create", ResourceType.STUDENT, ActionType.CREATE, "Create new students"),
            ("student.read", ResourceType.STUDENT, ActionType.READ, "View student information"),
            ("student.update", ResourceType.STUDENT, ActionType.UPDATE, "Update student information"),
            ("student.delete", ResourceType.STUDENT, ActionType.DELETE, "Delete students"),
            ("student.import", ResourceType.STUDENT, ActionType.IMPORT, "Bulk import students"),

            # Add more permissions as needed...
        ]

        for name, resource, action, description in default_permissions:
            existing = await self.permissions_collection.find_one({"name": name})
            if not existing:
                await self.create_permission(CreatePermissionRequest(
                    name=name,
                    resource=resource,
                    action=action,
                    description=description
                ))

        # Create default roles
        default_roles = [
            {
                "name": "superadmin",
                "display_name": "Super Super Admin",
                "description": "Ultimate system administrator with full access",
                "permissions": [],  # Will get all permissions
                "is_system": True,
                "priority": 100
            },
            {
                "name": "super_admin",
                "display_name": "Super Admin",
                "description": "System administrator with full access",
                "permissions": [],  # Will get all permissions
                "is_system": True,
                "priority": 90
            },
            {
                "name": "branch_admin",
                "display_name": "Branch Admin",
                "description": "Branch administrator with branch-level access",
                "permissions": [],  # Will be configured based on needs
                "is_system": True,
                "branch_specific": True,
                "priority": 70
            },
            {
                "name": "teacher",
                "display_name": "Teacher",
                "description": "Teacher with class and student management access",
                "permissions": [],  # Will be configured based on needs
                "is_system": True,
                "priority": 50
            },
            {
                "name": "student",
                "display_name": "Student",
                "description": "Student with limited access",
                "permissions": [],  # Will be configured based on needs
                "is_system": True,
                "priority": 30
            },
            {
                "name": "parent",
                "display_name": "Parent",
                "description": "Parent with access to child's information",
                "permissions": [],  # Will be configured based on needs
                "is_system": True,
                "priority": 20
            }
        ]

        for role_data in default_roles:
            existing = await self.roles_collection.find_one({"name": role_data["name"]})
            if not existing:
                # For super admin roles, grant all permissions
                if role_data["name"] in ["superadmin", "super_admin"]:
                    all_perms = await self.list_permissions()
                    role_data["permissions"] = [p.name for p in all_perms]

                await self.roles_collection.insert_one(role_data)

        logger.info("Default roles and permissions initialized successfully")