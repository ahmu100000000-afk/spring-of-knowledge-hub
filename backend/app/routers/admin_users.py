"""
Admin user management API routes with hierarchical role restrictions
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Optional
from bson import ObjectId
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field

from ..db import get_db
from ..utils.auth import get_password_hash
from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from ..utils.validation import convert_objectid_to_string


router = APIRouter(tags=["Admin User Management"])


class AdminPermissionChecker:
    """Permission checker with admin role fallback"""

    def __init__(self, permissions: List[str]):
        self.permissions = permissions

    async def __call__(
        self,
        current_user: dict = Depends(get_current_user_permissions),
        db = Depends(get_db)
    ) -> dict:
        """Check permissions with admin fallback"""
        try:
            if not current_user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required"
                )

            # Allow admin roles to access endpoints
            user_role = current_user.get('role', '').lower()
            admin_roles = ['admin', 'superadmin', 'superadmin', 'super_admin', 'hqadmin', 'hq_admin', 'branch_admin', 'registrar']

            if user_role in admin_roles:
                return current_user

            # For non-admin users, check dynamic RBAC permissions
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
            raise
        except Exception as e:
            print(f"ERROR: Unexpected error in AdminPermissionChecker: {e}")
            import traceback
            traceback.print_exc()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permission check failed"
            )


class CreateUserRequest(BaseModel):
    """Request model for creating a new user with role assignment"""
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str
    phone: Optional[str] = None
    role: str  # Role name (e.g., 'admin', 'superadmin', 'teacher', etc.)
    branch_id: Optional[str] = None
    is_active: bool = True


class UserResponse(BaseModel):
    """User response model"""
    id: str
    email: Optional[str] = None
    full_name: str
    phone: Optional[str] = None
    role: str
    branch_id: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# Role hierarchy for determining who can create which roles
ROLE_HIERARCHY = {
    "superadmin": 1,  # Highest level - can create anyone
    "super_super_admin": 1,
    "superadmin": 2,  # Can create admins and below, but not superadmin
    "super_admin": 2,
    "hqadmin": 3,  # Can create branch admins and below
    "hq_admin": 3,
    "admin": 4,  # Can create teachers, students, parents
    "branch_admin": 4,
    "registrar": 5,  # Can create students and parents
    "teacher": 6,  # Cannot create users
    "accountant": 6,
    "parent": 7,
    "student": 7
}


def get_role_level(role: str) -> int:
    """Get the hierarchy level of a role"""
    role_normalized = role.lower().strip()
    return ROLE_HIERARCHY.get(role_normalized, 999)  # Unknown roles get lowest priority


def can_create_role(creator_role: str, target_role: str) -> bool:
    """Check if a creator can create a user with the target role"""
    creator_level = get_role_level(creator_role)
    target_level = get_role_level(target_role)

    # Supersuperadmin can create anyone
    if creator_level == 1:
        return True

    # Superadmin can create anyone except superadmin
    if creator_level == 2 and target_level > 1:
        return True

    # HQ Admin can create branch admins and below
    if creator_level == 3 and target_level > 2:
        return True

    # Branch Admin can create teachers, students, parents
    if creator_level == 4 and target_level > 4:
        return True

    # Registrar can create students and parents only
    if creator_level == 5 and target_level >= 7:
        return True

    return False


def get_creatable_roles(creator_role: str) -> List[dict]:
    """Get list of roles that the creator can create"""
    creator_level = get_role_level(creator_role)

    all_roles = [
        {"value": "superadmin", "label": "Super Super Admin", "description": "Highest level administrator with full system access", "level": 1},
        {"value": "superadmin", "label": "Super Admin", "description": "System administrator with extensive permissions", "level": 2},
        {"value": "hqadmin", "label": "HQ Admin", "description": "Headquarters administrator managing multiple branches", "level": 3},
        {"value": "admin", "label": "Admin", "description": "Branch administrator with full branch access", "level": 4},
        {"value": "branch_admin", "label": "Branch Admin", "description": "Branch-level administrator", "level": 4},
        {"value": "registrar", "label": "Registrar", "description": "Student enrollment and registration manager", "level": 5},
        {"value": "teacher", "label": "Teacher", "description": "Teaching staff member", "level": 6},
        {"value": "accountant", "label": "Accountant", "description": "Financial management staff", "level": 6},
        {"value": "parent", "label": "Parent", "description": "Parent or guardian", "level": 7},
        {"value": "student", "label": "Student", "description": "Student user", "level": 7}
    ]

    # Filter roles based on creator's level
    creatable = []
    for role in all_roles:
        if can_create_role(creator_role, role["value"]):
            creatable.append(role)

    return creatable


@router.get(
    "/creatable-roles",
    response_model=List[dict]
)
async def get_creatable_roles_endpoint(
    current_user=Depends(AdminPermissionChecker(["user.create"]))
):
    """Get list of roles that the current user can create"""
    user_role = current_user.get("role", "").lower()
    return get_creatable_roles(user_role)


@router.post(
    "/create-user",
    response_model=UserResponse
)
async def create_user_with_role(
    request: CreateUserRequest,
    db=Depends(get_db),
    current_user=Depends(AdminPermissionChecker(["user.create"]))
):
    """
    Create a new user with role assignment

    Role hierarchy restrictions:
    - superadmin: Can create anyone including other superadmins
    - superadmin: Can create admins and below (not superadmin)
    - hqadmin/admin/branch_admin: Can create teachers, students, parents
    - registrar: Can create students and parents only
    """
    users_collection = db.users
    user_role = current_user.get("role", "").lower()
    target_role = request.role.lower()

    # Check if creator can create this role
    if not can_create_role(user_role, target_role):
        creator_level = get_role_level(user_role)
        target_level = get_role_level(target_role)

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient permissions. Your role ({user_role}) cannot create users with role ({target_role}). You can only create roles below your level."
        )

    # Check if email already exists
    existing_user = await users_collection.find_one({"email": request.email})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    # For branch-level admins, enforce branch restriction
    branch_id = request.branch_id
    creator_branch = current_user.get("branch_id")

    if user_role in ["admin", "branch_admin", "registrar"] and creator_branch:
        # Branch-level creators can only create users in their branch
        branch_id = creator_branch
    elif branch_id:
        # Validate branch exists for higher-level admins
        branch = await db.branches.find_one({"_id": ObjectId(branch_id)})
        if not branch:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid branch_id"
            )

    # Create user document
    now = datetime.utcnow()
    user_doc = {
        "email": request.email,
        "password_hash": get_password_hash(request.password),
        "full_name": request.full_name,
        "phone": request.phone,
        "role": target_role,
        "branch_id": branch_id,
        "is_active": request.is_active,
        "created_at": now,
        "updated_at": now,
        "created_by": current_user.get("user_id")
    }

    # Insert user
    result = await users_collection.insert_one(user_doc)

    # Fetch created user
    created_user = await users_collection.find_one({"_id": result.inserted_id})

    return UserResponse(
        id=str(created_user["_id"]),
        email=created_user["email"],
        full_name=created_user["full_name"],
        phone=created_user.get("phone"),
        role=created_user["role"],
        branch_id=convert_objectid_to_string(created_user.get("branch_id")),
        is_active=created_user.get("is_active", True),
        created_at=created_user["created_at"],
        updated_at=created_user["updated_at"]
    )


@router.get(
    "/",
    response_model=List[UserResponse]
)
async def list_admin_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    role: Optional[str] = Query(None),
    branch_id: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db=Depends(get_db),
    current_user=Depends(get_current_user_permissions)
):
    """List all users with filtering"""
    users_collection = db.users
    user_role = current_user.get("role", "").lower()

    # Build query
    query = {}

    # Branch restriction for branch-level admins
    if user_role in ["admin", "branch_admin", "registrar"]:
        creator_branch = current_user.get("branch_id")
        if creator_branch:
            query["branch_id"] = creator_branch
    elif branch_id:
        query["branch_id"] = branch_id

    # Role filter
    if role:
        query["role"] = role.lower()

    # Search filter
    if search:
        query["$or"] = [
            {"email": {"$regex": search, "$options": "i"}},
            {"full_name": {"$regex": search, "$options": "i"}}
        ]

    # Fetch users
    cursor = users_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
    users = await cursor.to_list(length=limit)

    return [
        UserResponse(
            id=str(user["_id"]),
            email=user.get("email"),
            full_name=user.get("full_name", ""),
            phone=user.get("phone"),
            role=user.get("role", ""),
            branch_id=convert_objectid_to_string(user.get("branch_id")),
            is_active=user.get("is_active", True),
            created_at=user.get("created_at", datetime.utcnow()),
            updated_at=user.get("updated_at", datetime.utcnow())
        )
        for user in users
    ]
