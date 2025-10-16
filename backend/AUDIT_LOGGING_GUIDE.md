# Audit Logging Implementation Guide

## Overview
This guide shows how to add audit logging to endpoints across the application.

## Quick Start

### Method 1: Using the Audit Decorator (Recommended for new code)

The audit decorator automatically logs actions and handles errors. It extracts user info from `current_user` dependency automatically.

```python
from app.utils.audit_logger import audit_action, AuditAction, AuditSeverity

@router.post("/students")
@audit_action(action=AuditAction.CREATE, resource_type="student")
async def create_student(
    request: StudentCreate,
    db=Depends(get_db),
    current_user=Depends(get_current_user)  # Required: decorator needs this
):
    # Your endpoint logic here
    student = await student_service.create(request, db)
    return student
```

**Important Notes:**
- The decorator requires `current_user` as a dependency parameter
- It automatically extracts `user_id`, `email`, `role`, and `branch_id` from `current_user`
- It logs both successful and failed operations automatically
- Failed operations are logged with ERROR severity
- Use `AuditAction` enum values (e.g., `AuditAction.CREATE`, `AuditAction.UPDATE`, `AuditAction.DELETE`)

### Method 2: Manual Logging (Recommended for existing code)

```python
from app.utils.audit_logger import get_audit_logger

@router.post("/students")
async def create_student(
    request: StudentCreate,
    db=Depends(get_db),
    current_user=Depends(get_current_user)
):
    audit_logger = get_audit_logger()

    # Your endpoint logic
    result = await student_service.create(request)

    # Log the action
    await audit_logger.log_event(
        action="student_created",
        resource_type="student",
        resource_id=result.id,
        user_id=current_user['user_id'],
        details={
            "student_name": request.full_name,
            "grade_level": request.grade_level,
            # Include other relevant fields
        },
        success=True
    )

    return result
```

## Action Naming Convention

Use the following naming pattern: `{resource}_{action}`

Examples:
- `student_created`, `student_updated`, `student_deleted`
- `teacher_created`, `teacher_updated`, `teacher_deleted`
- `payment_created`, `payment_updated`, `payment_deleted`
- `grade_created`, `grade_updated`, `grade_deleted`
- `attendance_marked`, `attendance_updated`, `attendance_deleted`

## Resource Types

Common resource types:
- `student`
- `teacher`
- `class`
- `payment`
- `attendance`
- `exam`
- `grade`
- `user`
- `branch`
- `subject`
- `parent`
- `notification`
- `fee`
- `report`
- `backup`
- `inventory`

## What to Log

### Always Include:
1. **action**: What operation was performed
2. **resource_type**: What type of resource was affected
3. **resource_id**: The ID of the affected resource
4. **user_id**: Who performed the action
5. **success**: Whether the operation succeeded

### Optionally Include:
- **details**: Dictionary with specific information about the operation
  - Field changes (old vs new values for updates)
  - Important metadata
  - Related resource IDs
- **branch_id**: For branch-specific operations
- **severity**: INFO (default), WARNING, ERROR, CRITICAL

## Examples by Operation Type

### CREATE Operations
```python
await audit_logger.log_event(
    action="student_created",
    resource_type="student",
    resource_id=student.id,
    user_id=current_user['user_id'],
    details={
        "student_name": student.full_name,
        "admission_number": student.admission_number,
        "grade_level": student.grade_level_id,
        "branch_id": student.branch_id
    },
    success=True
)
```

### UPDATE Operations
```python
await audit_logger.log_event(
    action="student_updated",
    resource_type="student",
    resource_id=student_id,
    user_id=current_user['user_id'],
    details={
        "updated_fields": updates,  # Dict of fields that changed
        "student_name": student.full_name
    },
    success=True
)
```

### DELETE Operations
```python
await audit_logger.log_event(
    action="student_deleted",
    resource_type="student",
    resource_id=student_id,
    user_id=current_user['user_id'],
    details={
        "student_name": student.full_name,
        "admission_number": student.admission_number
    },
    success=True
)
```

### Complex Operations
```python
# Payment processing
await audit_logger.log_event(
    action="payment_processed",
    resource_type="payment",
    resource_id=payment.id,
    user_id=current_user['user_id'],
    details={
        "amount": payment.amount,
        "student_id": payment.student_id,
        "payment_method": payment.payment_method,
        "fee_category": payment.fee_category_id
    },
    success=True
)

# Bulk operations
await audit_logger.log_event(
    action="students_bulk_imported",
    resource_type="student",
    user_id=current_user['user_id'],
    details={
        "total_imported": len(imported_students),
        "failed_count": len(failed_records),
        "branch_id": branch_id
    },
    success=True
)
```

## Priority Endpoints to Add Logging

### Critical (High Priority):
1. **Student Management**: Create, Update, Delete, Enrollment
2. **Payment Operations**: Create, Update, Delete, Process
3. **User Management**: Create, Update, Delete, Role Changes
4. **Teacher Management**: Create, Update, Delete
5. **Grade/Exam**: Create, Update, Delete, Publish

### Important (Medium Priority):
6. **Attendance**: Mark, Update, Delete
7. **Class Management**: Create, Update, Delete
8. **Branch Operations**: Create, Update, Settings
9. **Communication**: Send messages, Announcements
10. **Reports**: Generate, Export

### Standard (Lower Priority):
11. **Inventory**: Add, Update, Delete items
12. **Subjects**: Create, Update, Delete
13. **Timetable**: Create, Update, Delete
14. **Calendar**: Create events, Update, Delete

## Error Handling

Always wrap audit logging in try-catch to prevent audit failures from breaking the main operation:

```python
try:
    await audit_logger.log_event(...)
except Exception as e:
    # Log error but don't fail the operation
    print(f"Audit logging failed: {e}")
```

Or use the decorator which handles this automatically.

## Testing

After adding audit logging, verify:
1. Actions appear in `/rbac/audit` endpoint
2. Details are captured correctly
3. Filters work (user, action, resource type)
4. Export functionality works

## Implementation Checklist

- [ ] Students router (create, update, delete, enroll)
- [ ] Teachers router (create, update, delete)
- [ ] Classes router (create, update, delete)
- [ ] Payments router (create, update, delete, process)
- [ ] Attendance router (mark, update, delete)
- [ ] Exams router (create, update, delete, publish)
- [ ] Grades router (create, update, delete, publish)
- [ ] Users router (create, update, delete)
- [ ] Branches router (create, update, settings)
- [ ] System settings (update configurations)
