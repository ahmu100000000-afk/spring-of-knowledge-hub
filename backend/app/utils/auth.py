import os
import secrets
from datetime import datetime, timedelta
from typing import Optional
import jwt
from passlib.context import CryptContext

# Password hashing with stronger configuration
pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
    bcrypt__rounds=12  # Increased rounds for better security
)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a hashed password."""
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception:
        return False

def get_password_hash(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)

# JWT settings with proper secret key generation
def get_secret_key() -> str:
    """Get or generate a secure secret key for JWT."""
    secret_key = os.getenv("JWT_SECRET_KEY")

    if not secret_key:
        # Generate a secure random key if not configured
        secret_key = secrets.token_urlsafe(32)
        # Log warning about using generated key
        import warnings
        warnings.warn(
            "JWT_SECRET_KEY not configured. Using generated key. "
            "Set JWT_SECRET_KEY environment variable for production.",
            RuntimeWarning
        )
    elif secret_key == "your-super-secret-jwt-key-change-this-in-production":
        # This is a reasonable default key for development
        pass  # Use the key as-is

    return secret_key

SECRET_KEY = get_secret_key()
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta if expires_delta else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.PyJWTError:
        return None

def check_branch_access(current_user: dict, resource_branch_id: str) -> bool:
    """
    Check if user has access to a resource in a specific branch.

    Args:
        current_user: Current user dict with roles and branch_id
        resource_branch_id: Branch ID of the resource being accessed

    Returns:
        True if user has access, False otherwise
    """
    # Superadmins can access all branches
    user_roles = current_user.get('roles', [])
    is_superadmin = any(
        role.get('name', '').lower() == 'superadmin'
        for role in user_roles
    )

    if is_superadmin:
        return True

    # Regular users can only access their own branch
    user_branch_id = current_user.get('branch_id')

    # Handle None or empty branch IDs
    if not resource_branch_id or not user_branch_id:
        return False

    return str(user_branch_id) == str(resource_branch_id)

def verify_branch_access(current_user: dict, resource_branch_id: str, resource_type: str = "resource") -> None:
    """
    Verify branch access and raise HTTPException if denied.

    Args:
        current_user: Current user dict
        resource_branch_id: Branch ID of the resource
        resource_type: Type of resource for error message

    Raises:
        HTTPException: 403 if access denied
    """
    from fastapi import HTTPException, status

    if not check_branch_access(current_user, resource_branch_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: You do not have permission to access this {resource_type}"
        )
