# Password Validation System Usage Guide

This guide demonstrates how to use the comprehensive password validation system implemented for student authentication.

## Overview

The password validation system consists of:

1. **Password Models** (`app/models/password.py`) - Data models for validation results, policies, and history
2. **Password Validator** (`app/utils/password_validator.py`) - Core validation and strength analysis
3. **Default Password Detector** (`app/utils/default_password_detector.py`) - Detects default student passwords
4. **Password History Service** (`app/services/password_history_service.py`) - Manages password history and prevents reuse

## Basic Usage

### 1. Simple Password Validation

```python
from app.utils.password_validator import validate_password

# Quick validation with default policy
result = validate_password("MySecureP@ssw0rd123!")

if result.is_valid:
    print("Password is valid!")
    print(f"Strength score: {result.score}")
    print(f"Strength level: {result.strength.level}")
else:
    print("Password is invalid:")
    for error in result.errors:
        print(f"  - {error}")
```

### 2. Advanced Password Validation with Custom Policy

```python
from app.utils.password_validator import PasswordValidator
from app.models.password import PasswordPolicyConfig

# Create custom policy
custom_policy = PasswordPolicyConfig(
    min_length=16,
    require_uppercase=True,
    require_lowercase=True,
    require_digits=True,
    require_special_chars=True,
    min_entropy=60.0,
    prevent_common_passwords=True,
    password_history_count=5
)

# Create validator with custom policy
validator = PasswordValidator(custom_policy)

# Validate password
result = validator.validate_password("MySecureP@ssw0rd123!")
print(f"Validation result: {result.is_valid}")
print(f"Strength: {result.strength.level.value}")
print(f"Suggestions: {result.suggestions}")
```

### 3. Default Password Detection

```python
from app.utils.default_password_detector import DefaultPasswordDetector
from app.models.student import Student

# Create detector
detector = DefaultPasswordDetector()

# Create student object
student = Student(
    id="1",
    student_id="SCH-2025-00001",
    first_name="John",
    grandfather_name="Doe",
    created_at=datetime.utcnow()
)

# Check if password is default
password = "john.doe321"
is_default = detector.is_default_student_password(password, student)

if is_default:
    print("This is a default password - user should change it")

    # Generate secure alternative
    alternative = detector.generate_secure_alternative(student)
    print(f"Suggested secure password: {alternative}")

    # Analyze risk
    risk = detector.analyze_password_risk(password, student)
    print(f"Risk level: {risk['risk_level']}")
    print(f"Risk score: {risk['risk_score']}")
```

### 4. Password History Management

```python
from app.services.password_history_service import PasswordHistoryService
from app.models.password import PasswordPolicyConfig
from motor.motor_async import AsyncIOMotorClient

# Initialize database connection
client = AsyncIOMotorClient("mongodb://localhost:27017")
db = client.school_management

# Create service
policy = PasswordPolicyConfig(password_history_count=5)
service = PasswordHistoryService(db, policy)

# Add password to history
student_id = "SCH-2025-00001"
password_hash = "pbkdf2_sha256$salt$hash"

entry_id = await service.add_to_password_history(
    student_id=student_id,
    password_hash=password_hash,
    is_default_password=True,
    change_reason="Initial password setup"
)

# Check if new password is in history
new_password = "MySecureP@ssw0rd123!"
is_reused = await service.is_password_reused(student_id, new_password)

if is_reused:
    print("Password has been used before - please choose a different one")
else:
    print("Password is not in history - safe to use")

# Get password statistics
stats = await service.get_student_password_stats(student_id)
print(f"Total passwords used: {stats['total_passwords']}")
print(f"Current password age: {stats['current_password_age_days']} days")
```

### 5. Complete Password Change Workflow

```python
async def change_student_password(
    student_id: str,
    current_password: str,
    new_password: str,
    confirm_password: str,
    ip_address: str,
    user_agent: str
) -> dict:
    """Complete password change workflow."""

    # Initialize services
    policy = PasswordPolicyConfig(password_history_count=5)
    service = PasswordHistoryService(db, policy)
    validator = PasswordValidator(policy)
    detector = DefaultPasswordDetector()

    # Get student information
    student = await db.students.find_one({"student_id": student_id})
    if not student:
        return {"success": False, "error": "Student not found"}

    # Step 1: Validate password change request
    validation_result = await service.validate_password_change(
        student_id=student_id,
        current_password=current_password,
        new_password=new_password,
        confirm_password=confirm_password,
        ip_address=ip_address,
        user_agent=user_agent
    )

    if not validation_result["success"]:
        return validation_result

    # Step 2: Check if it's a default password
    is_default = detector.is_default_student_password(new_password, student)

    # Step 3: Additional validation
    password_validation = validator.validate_password(new_password)

    if not password_validation.is_valid:
        return {
            "success": False,
            "errors": password_validation.errors,
            "warnings": password_validation.warnings
        }

    # Step 4: Hash the new password
    new_password_hash = hash_password(new_password)  # Your existing hash function

    # Step 5: Add to history
    await service.add_to_password_history(
        student_id=student_id,
        password_hash=new_password_hash,
        password_strength=password_validation.strength,
        is_default_password=is_default,
        change_reason="Student password change"
    )

    # Step 6: Update student record
    await db.students.update_one(
        {"student_id": student_id},
        {
            "$set": {
                "password_hash": new_password_hash,
                "password_changed": True,
                "password_last_changed_at": datetime.utcnow(),
                "failed_login_attempts": 0,
                "account_locked": False
            }
        }
    )

    # Step 7: Log successful change
    await service.log_password_security_event(
        student_id=student_id,
        event_type="password_changed",
        event_description="Student successfully changed password",
        success=True,
        ip_address=ip_address,
        user_agent=user_agent,
        details={
            "password_score": password_validation.score,
            "password_strength": password_validation.strength.level.value
        }
    )

    return {
        "success": True,
        "message": "Password changed successfully",
        "password_strength": password_validation.strength.level.value,
        "warnings": password_validation.warnings
    }
```

### 6. Password Security Monitoring

```python
async def get_password_security_report(days: int = 30) -> dict:
    """Generate password security report."""

    service = PasswordHistoryService(db)

    # Get compliance report
    compliance = await service.get_password_compliance_report(days)

    # Get students using default passwords
    default_password_students = await db.students.count_documents({
        "password_changed": False
    })

    # Get students with weak passwords
    weak_password_students = await db.students.count_documents({
        "password_strength_score": {"$lt": 60}
    })

    # Get recent security events
    security_pipeline = [
        {
            "$match": {
                "timestamp": {"$gte": datetime.utcnow() - timedelta(days=days)}
            }
        },
        {
            "$group": {
                "_id": "$event_type",
                "count": {"$sum": 1},
                "success_rate": {
                    "$avg": {"$cond": ["$success", 1, 0]}
                }
            }
        }
    ]

    security_events = await db.password_security_events.aggregate(security_pipeline).to_list(None)

    return {
        "period_days": days,
        "compliance": compliance,
        "students_using_default_passwords": default_password_students,
        "students_with_weak_passwords": weak_password_students,
        "security_events": security_events,
        "generated_at": datetime.utcnow()
    }
```

### 7. Generating Secure Passwords

```python
from app.utils.password_validator import generate_secure_password

# Generate password with default settings
password = generate_secure_password()
print(f"Generated password: {password}")

# Generate password with custom length
password = generate_secure_password(length=20)
print(f"Generated password (20 chars): {password}")

# Generate password with custom policy
custom_policy = PasswordPolicyConfig(
    min_length=16,
    special_chars="!@#$%^&*"
)
password = generate_secure_password(length=16, policy_config=custom_policy)
print(f"Generated password (custom policy): {password}")
```

## API Integration Examples

### FastAPI Endpoint for Password Validation

```python
from fastapi import APIRouter, HTTPException, Depends
from app.models.password import PasswordValidationRequest, PasswordValidationResult
from app.utils.password_validator import PasswordValidator

router = APIRouter(prefix="/password", tags=["password"])

@router.post("/validate", response_model=PasswordValidationResult)
async def validate_password_endpoint(
    request: PasswordValidationRequest,
    validator: PasswordValidator = Depends()
):
    """Validate password strength and requirements."""

    result = validator.validate_password(request.password)

    if not result.is_valid and request.raise_on_invalid:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Password does not meet requirements",
                "errors": result.errors,
                "suggestions": result.suggestions
            }
        )

    return result

@router.get("/generate")
async def generate_password_endpoint(
    length: int = 16,
    include_symbols: bool = True
):
    """Generate a secure password."""

    policy = PasswordPolicyConfig(
        min_length=length,
        require_special_chars=include_symbols
    )

    password = generate_secure_password(length, policy)

    return {
        "password": password,
        "length": len(password),
        "includes_symbols": include_symbols
    }
```

### Student Password Change Endpoint

```python
@router.post("/students/{student_id}/change-password")
async def change_student_password_endpoint(
    student_id: str,
    request: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Change student password."""

    # Only allow students to change their own password or admins
    if current_user.role != "admin" and current_user.student_id != student_id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Validate and change password
    result = await change_student_password(
        student_id=student_id,
        current_password=request.current_password,
        new_password=request.new_password,
        confirm_password=request.confirm_password,
        ip_address=request.client.host,
        user_agent=request.headers.get("user-agent", "")
    )

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result)

    return result
```

## Configuration

### Environment Variables

```bash
# Password policy settings
PASSWORD_MIN_LENGTH=12
PASSWORD_REQUIRE_UPPERCASE=true
PASSWORD_REQUIRE_LOWERCASE=true
PASSWORD_REQUIRE_DIGITS=true
PASSWORD_REQUIRE_SPECIAL_CHARS=true
PASSWORD_MIN_ENTROPY=50.0
PASSWORD_HISTORY_COUNT=5
PASSWORD_PREVENT_REUSE=true

# Security settings
MAX_LOGIN_ATTEMPTS=5
ACCOUNT_LOCKOUT_DURATION=30  # minutes
SESSION_TIMEOUT=60  # minutes
```

### Custom Policy Configuration

```python
# config/password_policy.py
from app.models.password import PasswordPolicyConfig

# Development policy (less strict)
DEVELOPMENT_POLICY = PasswordPolicyConfig(
    min_length=8,
    require_uppercase=True,
    require_lowercase=True,
    require_digits=True,
    require_special_chars=False,
    min_entropy=30.0,
    password_history_count=3
)

# Production policy (strict)
PRODUCTION_POLICY = PasswordPolicyConfig(
    min_length=12,
    require_uppercase=True,
    require_lowercase=True,
    require_digits=True,
    require_special_chars=True,
    min_entropy=50.0,
    password_history_count=10,
    prevent_common_passwords=True,
    prevent_repeated_patterns=True,
    prevent_keyboard_patterns=True
)

# Student policy (balanced)
STUDENT_POLICY = PasswordPolicyConfig(
    min_length=10,
    require_uppercase=True,
    require_lowercase=True,
    require_digits=True,
    require_special_chars=True,
    min_entropy=40.0,
    password_history_count=5
)
```

## Testing

Run the comprehensive test suite:

```bash
# Run all password validation tests
pytest backend/tests/test_password_validation.py -v

# Run specific test classes
pytest backend/tests/test_password_validation.py::TestPasswordValidator -v
pytest backend/tests/test_password_validation.py::TestDefaultPasswordDetector -v
pytest backend/tests/test_password_validation.py::TestPasswordHistoryService -v

# Run with coverage
pytest backend/tests/test_password_validation.py --cov=app.utils.password_validator --cov=app.utils.default_password_detector --cov=app.services.password_history_service -v
```

## Best Practices

1. **Use Strong Default Policies**: Start with strict policies and relax only if necessary
2. **Educate Users**: Provide clear feedback about password requirements
3. **Monitor Security Events**: Track password changes, failed attempts, and suspicious activity
4. **Regular Audits**: Periodically review password policies and security reports
5. **Gradual Enforcement**: Gradually increase password requirements over time
6. **User-Friendly Messages**: Provide helpful suggestions instead of just errors
7. **Secure Logging**: Never log actual passwords, only hashes and metadata
8. **Rate Limiting**: Implement rate limiting for password validation attempts

## Security Considerations

1. **Constant-Time Comparison**: Use constant-time comparison for password hashes
2. **Secure Random Generation**: Use cryptographically secure random number generators
3. **Memory Sanitization**: Clear password data from memory when no longer needed
4. **HTTPS Only**: Always use HTTPS for password-related endpoints
5. **Input Validation**: Validate all inputs before processing
6. **Error Handling**: Don't leak sensitive information in error messages
7. **Audit Trail**: Maintain comprehensive audit logs for all password operations

## Troubleshooting

### Common Issues

1. **Password Too Weak**: Check the validation requirements and suggestions
2. **Default Password Detection**: Verify name normalization and pattern matching
3. **Password History Issues**: Check database connectivity and history limits
4. **Performance Issues**: Monitor validation times, especially for complex passwords
5. **Integration Problems**: Verify database schemas and model compatibility

### Debug Mode

Enable debug mode for detailed logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)

# Debug password validation
validator = PasswordValidator()
result = validator.validate_password("testpassword")
print(f"Debug result: {result.dict()}")
```

This comprehensive password validation system provides robust security for student accounts while maintaining usability and providing helpful feedback to users.