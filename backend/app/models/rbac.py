"""
Dynamic RBAC models for MongoDB
"""
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


class ResourceType(str, Enum):
    """Types of resources that can have permissions - Common ones listed, but any string is accepted"""
    USER = "user"
    USERS = "users"
    STUDENT = "student"
    TEACHER = "teacher"
    CLASS = "class"
    PAYMENT = "payment"
    ATTENDANCE = "attendance"
    GRADE = "grade"
    GRADE_LEVEL = "grade_level"
    BEHAVIOR = "behavior"
    REPORT = "report"
    BRANCH = "branch"
    SYSTEM = "system"
    SYSTEM_SETTINGS = "system_settings"
    RBAC = "rbac"
    INVENTORY = "inventory"
    ANNOUNCEMENT = "announcement"
    MESSAGE = "message"
    NOTIFICATION = "notification"
    COMMUNICATION = "communication"
    DISCIPLINE = "discipline"
    EXAM = "exam"
    SUBJECT = "subject"
    CALENDAR = "calendar"
    TIMETABLE = "timetable"
    FEE = "fee"
    RECEIPT = "receipt"
    PARENT = "parent"
    QUESTION_BANK = "question_bank"
    UPLOAD = "upload"
    BACKUP = "backup"
    MONITORING = "monitoring"
    ROLE = "role"
    PERMISSION = "permission"


class ActionType(str, Enum):
    """Actions that can be performed on resources"""
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    EXPORT = "export"
    IMPORT = "import"
    APPROVE = "approve"
    REJECT = "reject"
    GENERATE = "generate"
    SEND = "send"
    MANAGE = "manage"
    VIEW = "view"
    VIEW_ALL = "view_all"  # View all records across branches
    VIEW_OWN = "view_own"  # View only own records
    VIEW_BRANCH = "view_branch"  # View only branch records
    VIEW_PERMISSIONS = "view_permissions"
    MANAGE_PERMISSIONS = "manage_permissions"
    VIEW_ROLES = "view_roles"
    MANAGE_ROLES = "manage_roles"
    ADMIN = "admin"


class PermissionModel(BaseModel):
    """MongoDB model for permissions"""
    id: Optional[str] = Field(None, alias="_id")
    name: str = Field(..., description="Unique permission name")
    resource: str = Field(..., description="Resource this permission applies to")
    action: str = Field(..., description="Action allowed on the resource")
    description: Optional[str] = Field(None, description="Human-readable description")
    context: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional context/constraints")
    is_active: bool = Field(True, description="Whether this permission is active")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        json_encoders = {datetime: lambda v: v.isoformat()}


class RoleModel(BaseModel):
    """MongoDB model for roles"""
    id: Optional[str] = Field(None, alias="_id")
    name: str = Field(..., description="Unique role name")
    display_name: str = Field(..., description="Human-readable role name")
    description: Optional[str] = Field(None, description="Role description")
    permissions: List[str] = Field(default_factory=list, description="List of permission IDs")
    inherits_from: Optional[List[str]] = Field(default_factory=list, description="List of role IDs to inherit from")
    is_system: bool = Field(False, description="Whether this is a system role (cannot be deleted)")
    is_active: bool = Field(True, description="Whether this role is active")
    priority: int = Field(0, description="Role priority (higher = more important)")
    branch_specific: bool = Field(False, description="Whether this role is branch-specific")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        json_encoders = {datetime: lambda v: v.isoformat()}


class RoleWithPermissionsModel(BaseModel):
    """Role model with expanded permission details for API responses"""
    id: Optional[str] = Field(None, alias="_id")
    name: str
    display_name: str
    description: Optional[str] = None
    permissions: List[PermissionModel] = Field(default_factory=list, description="Expanded permission details")
    inherits_from: Optional[List[str]] = Field(default_factory=list)
    is_system: bool = False
    is_active: bool = True
    priority: int = 0
    branch_specific: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        json_encoders = {datetime: lambda v: v.isoformat()}


class UserRoleModel(BaseModel):
    """MongoDB model for user-role assignments"""
    id: Optional[str] = Field(None, alias="_id")
    user_id: str = Field(..., description="User ID")
    role_id: str = Field(..., description="Role ID")
    branch_id: Optional[str] = Field(None, description="Branch ID (for branch-specific roles)")
    granted_by: str = Field(..., description="ID of user who granted this role")
    granted_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = Field(None, description="When this role assignment expires")
    is_active: bool = Field(True, description="Whether this assignment is active")
    context: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional context")

    class Config:
        populate_by_name = True
        json_encoders = {datetime: lambda v: v.isoformat()}


class PermissionCacheModel(BaseModel):
    """MongoDB model for caching computed permissions"""
    id: Optional[str] = Field(None, alias="_id")
    user_id: str = Field(..., description="User ID")
    branch_id: Optional[str] = Field(None, description="Branch ID")
    permissions: List[str] = Field(default_factory=list, description="Computed permission names")
    roles: List[str] = Field(default_factory=list, description="User's role names")
    computed_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime = Field(..., description="When this cache expires")

    class Config:
        populate_by_name = True
        json_encoders = {datetime: lambda v: v.isoformat()}


# Request/Response models for API

class CreatePermissionRequest(BaseModel):
    name: str
    resource: str  # Changed from ResourceType enum to str to allow any resource
    action: str  # Changed from ActionType enum to str to allow any action
    description: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


class UpdatePermissionRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class CreateRoleRequest(BaseModel):
    name: str
    display_name: str
    description: Optional[str] = None
    permissions: List[str] = Field(default_factory=list)
    inherits_from: Optional[List[str]] = None
    branch_specific: bool = False
    priority: int = 0


class UpdateRoleRequest(BaseModel):
    display_name: Optional[str] = None
    description: Optional[str] = None
    permissions: Optional[List[str]] = None
    inherits_from: Optional[List[str]] = None
    is_active: Optional[bool] = None
    priority: Optional[int] = None


class AssignRoleRequest(BaseModel):
    user_id: Optional[str] = None  # Set from URL path parameter
    role_id: str
    branch_id: Optional[str] = None
    expires_at: Optional[datetime] = None
    context: Optional[Dict[str, Any]] = None
    granted_by: Optional[str] = None  # Set by endpoint from current user


class RevokeRoleRequest(BaseModel):
    user_id: str
    role_id: str
    branch_id: Optional[str] = None


class UpdateRoleAssignmentRequest(BaseModel):
    """Request to update a role assignment"""
    branch_id: Optional[str] = None
    expires_at: Optional[datetime] = None
    is_active: Optional[bool] = None


class UserPermissionsResponse(BaseModel):
    user_id: str
    roles: List[Dict[str, Any]]
    permissions: List[str]
    branch_id: Optional[str] = None
    cached: bool = False
    computed_at: datetime