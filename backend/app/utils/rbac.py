from enum import Enum
from typing import Dict, List, Set
from functools import wraps
from fastapi import HTTPException, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from .auth import decode_access_token
from .audit_logger import get_audit_logger, AuditAction, AuditSeverity
import asyncio

security = HTTPBearer()

class Role(str, Enum):
    SUPERADMIN = "superadmin"  # Top-level god access
    SUPER_ADMIN = "super_admin"
    HQ_ADMIN = "hq_admin"
    BRANCH_ADMIN = "branch_admin"
    HQ_REGISTRAR = "hq_registrar"
    REGISTRAR = "registrar"
    ADMIN = "admin"  # Legacy support
    TEACHER = "teacher"
    STUDENT = "student"
    PARENT = "parent"

class Permission(str, Enum):
    # User Management
    CREATE_USER = "user.create"
    READ_USER = "user.read"
    UPDATE_USER = "user.update"
    DELETE_USER = "user.delete"
    MANAGE_USER = "user.manage"  # Grants all CRUD user permissions

    # Student Management
    CREATE_STUDENT = "student.create"
    READ_STUDENT = "student.read"
    UPDATE_STUDENT = "student.update"
    DELETE_STUDENT = "student.delete"
    MANAGE_STUDENT = "student.manage"  # Grants all CRUD student permissions

    # Academic Management (Complete CRUD)
    CREATE_CLASS = "class.create"
    READ_CLASS = "class.read"
    UPDATE_CLASS = "class.update"
    DELETE_CLASS = "class.delete"
    MANAGE_CLASS = "class.manage"  # Grants all CRUD class permissions

    # Teacher Management
    READ_TEACHER = "teacher.read"

    # Attendance Management (Complete CRUD)
    CREATE_ATTENDANCE = "attendance.create"
    READ_ATTENDANCE = "attendance.read"
    UPDATE_ATTENDANCE = "attendance.update"
    DELETE_ATTENDANCE = "attendance.delete"
    MANAGE_ATTENDANCE = "attendance.manage"

    # Financial Management
    CREATE_PAYMENT = "payment.create"
    READ_PAYMENT = "payment.read"
    UPDATE_PAYMENT = "payment.update"
    DELETE_PAYMENT = "payment.delete"
    MANAGE_PAYMENT = "payment.manage"  # Grants all CRUD payment permissions
    VIEW_FINANCIAL_REPORTS = "report.financial"

    # Academic Records (Complete CRUD)
    CREATE_GRADE = "grade.create"
    READ_GRADE = "grade.read"
    UPDATE_GRADE = "grade.update"
    DELETE_GRADE = "grade.delete"
    MANAGE_GRADE = "grade.manage"  # Grants all CRUD grade permissions

    # Exam Management (Complete CRUD)
    CREATE_EXAM = "exam.create"
    READ_EXAM = "exam.read"
    UPDATE_EXAM = "exam.update"
    DELETE_EXAM = "exam.delete"
    MANAGE_EXAM = "exam.manage"

    # Reports and Analytics
    VIEW_REPORTS = "report.view"

    # Notification Management (Complete CRUD)
    CREATE_NOTIFICATION = "notification.create"
    READ_NOTIFICATION = "notification.read"
    UPDATE_NOTIFICATION = "notification.update"
    DELETE_NOTIFICATION = "notification.delete"
    MANAGE_NOTIFICATION = "notification.manage"  # Used in notifications router

    # Announcement Management (Complete CRUD)
    CREATE_ANNOUNCEMENT = "announcement.create"
    READ_ANNOUNCEMENT = "announcement.read"
    UPDATE_ANNOUNCEMENT = "announcement.update"
    DELETE_ANNOUNCEMENT = "announcement.delete"
    MANAGE_ANNOUNCEMENT = "announcement.manage"  # Used in notifications router

    # Backup Management (Complete CRUD)
    CREATE_BACKUP = "backup.create"
    READ_BACKUP = "backup.read"
    UPDATE_BACKUP = "backup.update"
    DELETE_BACKUP = "backup.delete"
    MANAGE_BACKUP = "backup.manage"  # Used extensively in backups router

    # System Administration
    SYSTEM_SETTINGS = "system.settings"
    MANAGE_SYSTEM_PERMISSIONS = "system.manage_permissions"  # Used in RBAC router
    MANAGE_SYSTEM_ROLES = "system.manage_roles"  # Used in RBAC router

    # Calendar Management
    CREATE_CALENDAR = "calendar.create"
    READ_CALENDAR = "calendar.read"
    UPDATE_CALENDAR = "calendar.update"
    DELETE_CALENDAR = "calendar.delete"
    MANAGE_CALENDAR = "calendar.manage"

    # Timetable Management
    CREATE_TIMETABLE = "timetable.create"
    READ_TIMETABLE = "timetable.read"
    UPDATE_TIMETABLE = "timetable.update"
    DELETE_TIMETABLE = "timetable.delete"
    MANAGE_TIMETABLE = "timetable.manage"

    # Subject Management
    CREATE_SUBJECT = "subject.create"
    READ_SUBJECT = "subject.read"
    UPDATE_SUBJECT = "subject.update"
    DELETE_SUBJECT = "subject.delete"
    MANAGE_SUBJECT = "subject.manage"

    # Teacher Management (Complete CRUD)
    CREATE_TEACHER = "teacher.create"
    UPDATE_TEACHER = "teacher.update"
    DELETE_TEACHER = "teacher.delete"
    MANAGE_TEACHER = "teacher.manage"

    # Communication Management
    CREATE_COMMUNICATION = "communication.create"
    READ_COMMUNICATION = "communication.read"
    UPDATE_COMMUNICATION = "communication.update"
    DELETE_COMMUNICATION = "communication.delete"
    MANAGE_COMMUNICATION = "communication.manage"

    # Discipline Management
    CREATE_DISCIPLINE = "discipline.create"
    READ_DISCIPLINE = "discipline.read"
    UPDATE_DISCIPLINE = "discipline.update"
    DELETE_DISCIPLINE = "discipline.delete"
    MANAGE_DISCIPLINE = "discipline.manage"

    # Inventory Management
    CREATE_INVENTORY = "inventory.create"
    READ_INVENTORY = "inventory.read"
    UPDATE_INVENTORY = "inventory.update"
    DELETE_INVENTORY = "inventory.delete"
    MANAGE_INVENTORY = "inventory.manage"

    # Fee Management
    CREATE_FEE = "fee.create"
    READ_FEE = "fee.read"
    UPDATE_FEE = "fee.update"
    DELETE_FEE = "fee.delete"
    MANAGE_FEE = "fee.manage"

    # Report Management (Complete CRUD)
    CREATE_REPORT = "report.create"
    READ_REPORT = "report.read"
    UPDATE_REPORT = "report.update"
    DELETE_REPORT = "report.delete"
    EXPORT_REPORT = "report.export"
    MANAGE_REPORT = "report.manage"

    # Branch Management
    CREATE_BRANCH = "branch.create"
    READ_BRANCH = "branch.read"
    UPDATE_BRANCH = "branch.update"
    DELETE_BRANCH = "branch.delete"
    MANAGE_BRANCH = "branch.manage"

    # Superadmin exclusive permissions
    MANAGE_SUPERADMINS = "user.manage_superadmins"
    DATABASE_CLEANUP = "system.cleanup"

# Define role permissions mapping
ROLE_PERMISSIONS: Dict[Role, Set[Permission]] = {
    Role.SUPERADMIN: {
        # Ultimate god-level system access - all permissions
        *[perm for perm in Permission],
    },

    Role.SUPER_ADMIN: {
        # Full system access except superadmin exclusives
        *[perm for perm in Permission if perm not in {
            Permission.MANAGE_SUPERADMINS,
            Permission.DATABASE_CLEANUP,
        }],
    },
    
    Role.HQ_ADMIN: {
        # Most permissions except super admin specific ones
        # Using .manage permissions for full access
        Permission.MANAGE_USER,
        Permission.MANAGE_STUDENT,
        Permission.MANAGE_CLASS,
        Permission.MANAGE_TEACHER,
        Permission.MANAGE_PAYMENT,
        Permission.VIEW_FINANCIAL_REPORTS,
        Permission.MANAGE_GRADE,
        Permission.READ_ATTENDANCE,
        Permission.READ_EXAM,
        Permission.VIEW_REPORTS,
        Permission.MANAGE_NOTIFICATION,
        Permission.MANAGE_ANNOUNCEMENT,
        Permission.MANAGE_BACKUP,
        Permission.SYSTEM_SETTINGS,
        Permission.MANAGE_SYSTEM_PERMISSIONS,
        Permission.MANAGE_SYSTEM_ROLES,
        # New comprehensive .manage permissions
        Permission.MANAGE_CALENDAR,
        Permission.MANAGE_TIMETABLE,
        Permission.MANAGE_SUBJECT,
        Permission.MANAGE_COMMUNICATION,
        Permission.MANAGE_DISCIPLINE,
        Permission.MANAGE_INVENTORY,
        Permission.MANAGE_FEE,
        Permission.MANAGE_REPORT,
        Permission.MANAGE_BRANCH,
    },
    
    Role.BRANCH_ADMIN: {
        # Branch-level administration
        # Using .manage permissions for full access within branch
        Permission.CREATE_USER, Permission.READ_USER, Permission.UPDATE_USER,  # Can't delete users
        Permission.MANAGE_STUDENT,
        Permission.MANAGE_CLASS,
        Permission.MANAGE_TEACHER,
        Permission.MANAGE_PAYMENT,
        Permission.VIEW_FINANCIAL_REPORTS,
        Permission.MANAGE_GRADE,
        Permission.READ_ATTENDANCE,
        Permission.READ_EXAM,
        Permission.VIEW_REPORTS,
        Permission.MANAGE_NOTIFICATION,
        Permission.MANAGE_ANNOUNCEMENT,
        # New comprehensive .manage permissions (no branch.manage - they can't create branches)
        Permission.MANAGE_CALENDAR,
        Permission.MANAGE_TIMETABLE,
        Permission.MANAGE_SUBJECT,
        Permission.MANAGE_COMMUNICATION,
        Permission.MANAGE_DISCIPLINE,
        Permission.MANAGE_INVENTORY,
        Permission.MANAGE_FEE,
        Permission.MANAGE_REPORT,
    },
    
    Role.HQ_REGISTRAR: {
        # HQ-level registrar permissions
        Permission.CREATE_STUDENT, Permission.READ_STUDENT, Permission.UPDATE_STUDENT,
        Permission.READ_CLASS,
        Permission.READ_TEACHER,
        Permission.READ_PAYMENT, Permission.VIEW_FINANCIAL_REPORTS,
        Permission.CREATE_GRADE, Permission.READ_GRADE, Permission.UPDATE_GRADE,
        Permission.READ_ATTENDANCE,
        Permission.READ_EXAM,
        Permission.VIEW_REPORTS,
        # Read permissions for new resources
        Permission.READ_CALENDAR,
        Permission.READ_TIMETABLE,
        Permission.READ_SUBJECT,
        Permission.READ_COMMUNICATION,
        Permission.READ_DISCIPLINE,
        Permission.READ_INVENTORY,
        Permission.READ_FEE,
        Permission.READ_REPORT,
        Permission.READ_BRANCH,
    },
    
    Role.REGISTRAR: {
        # Branch-level registrar permissions
        Permission.CREATE_STUDENT, Permission.READ_STUDENT, Permission.UPDATE_STUDENT,
        Permission.READ_CLASS,
        Permission.READ_TEACHER,
        Permission.READ_PAYMENT,
        Permission.CREATE_GRADE, Permission.READ_GRADE, Permission.UPDATE_GRADE,
        Permission.READ_ATTENDANCE,
        Permission.READ_EXAM,
        Permission.VIEW_REPORTS,
        # Read permissions for new resources
        Permission.READ_CALENDAR,
        Permission.READ_TIMETABLE,
        Permission.READ_SUBJECT,
        Permission.READ_COMMUNICATION,
        Permission.READ_DISCIPLINE,
        Permission.READ_INVENTORY,
        Permission.READ_FEE,
        Permission.READ_REPORT,
    },
    
    Role.ADMIN: {
        # Legacy admin role - similar to branch admin
        Permission.CREATE_USER, Permission.READ_USER, Permission.UPDATE_USER,
        Permission.MANAGE_STUDENT,
        Permission.MANAGE_CLASS,
        Permission.MANAGE_TEACHER,
        Permission.MANAGE_PAYMENT,
        Permission.MANAGE_GRADE,
        Permission.READ_ATTENDANCE,
        Permission.READ_EXAM,
        Permission.VIEW_REPORTS,
        # New comprehensive .manage permissions (no branch.manage - legacy role)
        Permission.MANAGE_CALENDAR,
        Permission.MANAGE_TIMETABLE,
        Permission.MANAGE_SUBJECT,
        Permission.MANAGE_COMMUNICATION,
        Permission.MANAGE_DISCIPLINE,
        Permission.MANAGE_INVENTORY,
        Permission.MANAGE_FEE,
        Permission.MANAGE_REPORT,
    },
    
    Role.TEACHER: {
        # Teacher permissions
        Permission.READ_STUDENT, Permission.UPDATE_STUDENT,
        Permission.READ_CLASS,
        Permission.READ_TEACHER,
        Permission.READ_PAYMENT,
        Permission.CREATE_GRADE, Permission.READ_GRADE, Permission.UPDATE_GRADE,
        Permission.READ_ATTENDANCE,
        Permission.READ_EXAM,
        Permission.VIEW_REPORTS,
        # Read permissions for new resources
        Permission.READ_CALENDAR,
        Permission.READ_TIMETABLE,
        Permission.READ_SUBJECT,
        Permission.READ_COMMUNICATION,
        Permission.READ_DISCIPLINE,
    },
    
    Role.STUDENT: {
        # Student permissions
        Permission.READ_STUDENT,  # Only their own data
        Permission.READ_CLASS,    # Only their classes
        Permission.READ_GRADE,    # Only their grades
        Permission.READ_ATTENDANCE,  # Only their attendance
        Permission.READ_EXAM,  # Only their exams
        # Read permissions for schedules and communication
        Permission.READ_CALENDAR,
        Permission.READ_TIMETABLE,
        Permission.READ_SUBJECT,
        Permission.READ_COMMUNICATION,
    },
    
    Role.PARENT: {
        # Parent permissions
        Permission.READ_STUDENT,  # Only their children's data
        Permission.READ_CLASS,    # Only their children's classes
        Permission.READ_PAYMENT,  # Only their payment records
        Permission.READ_GRADE,    # Only their children's grades
        Permission.READ_ATTENDANCE,  # Only their children's attendance
        Permission.READ_EXAM,  # Only their children's exams
        # Read permissions for schedules and communication
        Permission.READ_CALENDAR,
        Permission.READ_TIMETABLE,
        Permission.READ_SUBJECT,
        Permission.READ_COMMUNICATION,
        Permission.READ_FEE,  # Can view fee structure
    },
}

# Define role hierarchy for access checks
ROLE_HIERARCHY: Dict[Role, int] = {
    Role.SUPERADMIN: 110,  # Highest level - god-level access
    Role.SUPER_ADMIN: 100,
    Role.HQ_ADMIN: 90,
    Role.BRANCH_ADMIN: 80,
    Role.HQ_REGISTRAR: 70,
    Role.REGISTRAR: 60,
    Role.ADMIN: 70,  # Legacy admin similar to registrar
    Role.TEACHER: 50,
    Role.STUDENT: 20,
    Role.PARENT: 30,
}

class RBACError(HTTPException):
    def __init__(self, detail: str = "Insufficient permissions"):
        super().__init__(status_code=403, detail=detail)

def has_permission(user_role: str, required_permission) -> bool:
    """Check if a user role has a specific permission."""
    try:
        # Handle legacy "superadmin" role format
        if user_role == "superadmin":
            user_role = "super_admin"

        role = Role(user_role)
        user_permissions = ROLE_PERMISSIONS.get(role, set())

        # Convert to string for comparison
        if hasattr(required_permission, 'value'):
            permission_str = required_permission.value
        else:
            permission_str = str(required_permission)

        # If user has .manage permission, grant all CRUD permissions for that resource
        if '.' in permission_str:
            resource, action = permission_str.split('.', 1)
            manage_permission_str = f"{resource}.manage"

            # Check if any permission in user_permissions matches the manage permission pattern
            for perm in user_permissions:
                if hasattr(perm, 'value') and perm.value == manage_permission_str:
                    return True
                elif str(perm) == manage_permission_str:
                    return True

        # Otherwise check specific permission
        return required_permission in user_permissions or any(
            (hasattr(perm, 'value') and perm.value == permission_str) or str(perm) == permission_str
            for perm in user_permissions
        )
    except ValueError:
        return False

def has_role_level(user_role: str, required_level: int) -> bool:
    """Check if a user role meets a minimum hierarchy level."""
    try:
        # Handle legacy "superadmin" role format
        if user_role == "superadmin":
            user_role = "super_admin"
        
        role = Role(user_role)
        return ROLE_HIERARCHY.get(role, 0) >= required_level
    except ValueError:
        return False

def can_access_role(user_role: str, target_role: str) -> bool:
    """Check if a user can access/manage another role."""
    try:
        # Handle legacy "superadmin" role format
        if user_role == "superadmin":
            user_role = "super_admin"
        if target_role == "superadmin":
            target_role = "super_admin"
            
        user_role_enum = Role(user_role)
        target_role_enum = Role(target_role)
        return ROLE_HIERARCHY.get(user_role_enum, 0) > ROLE_HIERARCHY.get(target_role_enum, 0)
    except ValueError:
        return False

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), request: Request = None):
    """Extract current user from JWT token with audit logging."""
    if not credentials:
        # Log failed authentication attempt
        audit_log = get_audit_logger()
        ip_address = None
        if request and hasattr(request, 'client'):
            ip_address = request.client.host if request.client else None
        
        asyncio.create_task(audit_log.log_event(
            action=AuditAction.LOGIN_FAILED,
            details={"reason": "No authorization header"},
            severity=AuditSeverity.WARNING,
            ip_address=ip_address,
            success=False
        ))
        raise HTTPException(status_code=401, detail="Authorization header required")
    
    payload = decode_access_token(credentials.credentials)
    if not payload:
        # Log invalid token attempt
        audit_log = get_audit_logger()
        ip_address = None
        if request and hasattr(request, 'client'):
            ip_address = request.client.host if request.client else None
        
        asyncio.create_task(audit_log.log_event(
            action=AuditAction.LOGIN_FAILED,
            details={"reason": "Invalid or expired token"},
            severity=AuditSeverity.WARNING,
            ip_address=ip_address,
            success=False
        ))
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    
    # Normalize role format for legacy compatibility
    user_role = payload.get('role')
    if user_role == 'superadmin':
        user_role = 'super_admin'
    
    return {
        'user_id': payload.get('sub'),
        'email': payload.get('email'),
        'role': user_role,
        'branch_id': payload.get('branch_id'),
        'full_name': payload.get('full_name', ''),
    }

def require_permission(permission: Permission):
    """Decorator to require specific permission with audit logging."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Get current user from kwargs (should be injected by dependency)
            current_user = kwargs.get('current_user')
            if not current_user:
                raise RBACError("Authentication required")
            
            user_role = current_user.get('role')
            granted = has_permission(user_role, permission)
            
            # Log permission check
            audit_log = get_audit_logger()
            request = kwargs.get('request')
            ip_address = None
            if request and hasattr(request, 'client'):
                ip_address = request.client.host if request.client else None
            
            # Use asyncio.create_task to avoid blocking
            asyncio.create_task(audit_log.log_permission_check(
                user_id=current_user.get('user_id'),
                user_role=user_role,
                required_permission=permission.value,
                granted=granted,
                endpoint=func.__name__,
                method="DECORATOR",
                ip_address=ip_address,
                branch_id=current_user.get('branch_id')
            ))
            
            if not granted:
                raise RBACError(f"Permission '{permission}' required")
            
            return await func(*args, **kwargs)
        return wrapper
    return decorator

def require_role(required_role: Role):
    """Decorator to require specific role."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            current_user = kwargs.get('current_user')
            if not current_user:
                raise RBACError("Authentication required")
            
            user_role = current_user.get('role')
            if user_role != required_role:
                raise RBACError(f"Role '{required_role}' required")
            
            return await func(*args, **kwargs)
        return wrapper
    return decorator

def require_min_role_level(min_level: int):
    """Decorator to require minimum role hierarchy level."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            current_user = kwargs.get('current_user')
            if not current_user:
                raise RBACError("Authentication required")
            
            user_role = current_user.get('role')
            if not has_role_level(user_role, min_level):
                raise RBACError("Insufficient role level")
            
            return await func(*args, **kwargs)
        return wrapper
    return decorator

def require_same_branch_or_hq():
    """Decorator to require same branch access or HQ role."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            current_user = kwargs.get('current_user')
            if not current_user:
                raise RBACError("Authentication required")
            
            user_role = current_user.get('role')
            user_branch_id = current_user.get('branch_id')
            
            # HQ roles can access all branches
            if user_role in [Role.SUPER_ADMIN, Role.HQ_ADMIN, Role.HQ_REGISTRAR]:
                return await func(*args, **kwargs)
            
            # For branch-specific roles, check branch access
            # This would need to be implemented based on the specific endpoint
            # For now, allow access if user has branch_id
            if user_branch_id:
                return await func(*args, **kwargs)
            
            raise RBACError("Branch access required")
        return wrapper
    return decorator

# Helper functions for common permission checks
def is_admin_role(role: str) -> bool:
    """Check if role is any type of admin."""
    # Handle legacy "superadmin" role format
    if role == "superadmin":
        role = "super_admin"
    return role in [Role.SUPERADMIN, Role.SUPER_ADMIN, Role.HQ_ADMIN, Role.BRANCH_ADMIN, Role.ADMIN]

def is_hq_role(role: str) -> bool:
    """Check if role is HQ-level."""
    # Handle legacy "superadmin" role format
    if role == "superadmin":
        role = "super_admin"
    return role in [Role.SUPERADMIN, Role.SUPER_ADMIN, Role.HQ_ADMIN, Role.HQ_REGISTRAR]

def is_registrar_role(role: str) -> bool:
    """Check if role is any type of registrar."""
    return role in [Role.HQ_REGISTRAR, Role.REGISTRAR]

def can_manage_users(role: str) -> bool:
    """Check if role can manage users."""
    return has_permission(role, Permission.CREATE_USER)

def can_view_financial_data(role: str) -> bool:
    """Check if role can view financial data."""
    return has_permission(role, Permission.VIEW_FINANCIAL_REPORTS)

def can_manage_academic_records(role: str) -> bool:
    """Check if role can manage academic records."""
    return has_permission(role, Permission.CREATE_GRADE)

def is_superadmin(role: str) -> bool:
    """Check if role is superadmin (god-level access with full system control)."""
    return role in [Role.SUPERADMIN, "superadmin"]

def can_manage_superadmins(role: str) -> bool:
    """Check if role can manage superadmins."""
    return has_permission(role, Permission.MANAGE_SUPERADMINS)

def can_perform_database_cleanup(role: str) -> bool:
    """Check if role can perform database cleanup operations."""
    # Superadmin has god-level access
    if is_superadmin(role):
        return True
    return has_permission(role, Permission.DATABASE_CLEANUP)

# Simplified permission helper functions - .manage permissions override individual CRUD permissions
def can_manage_resource(user_role: str, resource: str) -> bool:
    """Check if user can manage a resource (has .manage permission)"""
    manage_permission_str = f"{resource}.manage"

    # Create a mock permission for the manage permission
    try:
        # Check if this matches any existing permission enum
        for perm in Permission:
            if perm.value == manage_permission_str:
                return has_permission(user_role, perm)

        # If not found in enum, check if user has related permissions that would grant manage access
        role = Role(user_role) if user_role != "superadmin" else Role.SUPER_ADMIN
        user_permissions = ROLE_PERMISSIONS.get(role, set())

        # Look for any permission that contains the resource and suggests management
        for perm in user_permissions:
            if hasattr(perm, 'value') and perm.value.startswith(resource):
                action = perm.value.split('.', 1)[1]
                if action in ['manage', 'admin', 'delete', 'update']:
                    return True

        return False
    except ValueError:
        return False

def can_crud_resource(user_role: str, resource: str, action: str) -> bool:
    """
    Simplified CRUD permission check.
    If user has .manage permission for resource, they automatically get all CRUD actions.
    """
    # First check if user has manage permission
    if can_manage_resource(user_role, resource):
        return True

    # Otherwise check specific action
    permission_str = f"{resource}.{action}"

    # Find matching permission enum
    for perm in Permission:
        if perm.value == permission_str:
            return has_permission(user_role, perm)

    return False

def get_user_effective_permissions(user_role: str) -> set:
    """
    Get user's effective permissions including implied permissions from .manage rights
    """
    try:
        role = Role(user_role) if user_role != "superadmin" else Role.SUPER_ADMIN
        base_permissions = ROLE_PERMISSIONS.get(role, set())
        effective_permissions = set(base_permissions)

        # Add implied permissions from .manage rights
        for perm in base_permissions:
            if hasattr(perm, 'value') and '.' in perm.value:
                resource, action = perm.value.split('.', 1)
                if action == 'manage':
                    # Add all CRUD permissions for this resource
                    for crud_action in ['create', 'read', 'update', 'delete']:
                        crud_permission_str = f"{resource}.{crud_action}"
                        for crud_perm in Permission:
                            if crud_perm.value == crud_permission_str:
                                effective_permissions.add(crud_perm)

        return effective_permissions
    except ValueError:
        return set()

# Export commonly used functions and classes
__all__ = [
    'Role', 'Permission', 'RBACError',
    'has_permission', 'has_role_level', 'can_access_role',
    'get_current_user', 'require_permission', 'require_role',
    'require_min_role_level', 'require_same_branch_or_hq',
    'is_admin_role', 'is_hq_role', 'is_registrar_role', 'is_superadmin',
    'can_manage_users', 'can_view_financial_data', 'can_manage_academic_records',
    'can_manage_superadmins', 'can_perform_database_cleanup',
    'can_manage_resource', 'can_crud_resource', 'get_user_effective_permissions',
    'ROLE_PERMISSIONS', 'ROLE_HIERARCHY'
]