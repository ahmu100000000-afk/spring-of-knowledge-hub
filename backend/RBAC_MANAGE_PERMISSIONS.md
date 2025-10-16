# RBAC .manage Permission Expansion

## Overview

The RBAC system automatically expands `.manage` permissions to grant full CRUD (Create, Read, Update, Delete) access and additional operations for a resource.

## How It Works

When a user is assigned a permission with the `.manage` suffix (e.g., `student.manage`), the system automatically grants them ALL related permissions for that resource.

### Example

If a user has `student.manage`, they automatically get:

- ✅ `student.create` - Create new students
- ✅ `student.read` - View student information
- ✅ `student.update` - Update student data
- ✅ `student.delete` - Delete students
- ✅ `student.export` - Export student data
- ✅ `student.import` - Import/bulk upload students
- ✅ `student.approve` - Approve student records
- ✅ `student.reject` - Reject student records
- ✅ `student.generate` - Generate student-related documents
- ✅ `student.send` - Send notifications to students
- ✅ `student.view_all` - View all students across branches
- ✅ `student.view_own` - View own students
- ✅ `student.view_branch` - View students in their branch
- ✅ `student.manage` - The original manage permission

**Total: 14 permissions from 1 `.manage` permission**

## Expansion Rules

### Common Actions (Always Expanded)
- `create` - Create new resources
- `read` - View/read resources
- `update` - Modify existing resources
- `delete` - Remove resources
- `export` - Export resource data
- `import` - Import/bulk upload resources

### Extended Actions (May Not Exist for All Resources)
- `approve` - Approve resource records
- `reject` - Reject resource records
- `generate` - Generate related documents
- `send` - Send notifications/messages

### View Scopes (Access Level Permissions)
- `view_all` - Cross-branch access to all resources
- `view_own` - Access to user's own resources
- `view_branch` - Access to resources in user's branch

## Implementation Details

### Code Location

The expansion logic is implemented in:
- **Function**: `expand_manage_permissions()` in `/app/utils/dynamic_rbac.py`
- **Integration**: Used in `get_current_user_permissions()` and `check_permission()`

### Database Storage

- **Roles Collection**: Stores the base permission `student.manage`
- **Runtime Expansion**: Permissions are expanded dynamically when checking access
- **No Database Changes**: The database only stores the `.manage` permission; expansion happens in memory

### Performance

- **Cached**: Expanded permissions are cached along with user permissions
- **Cache TTL**: 1 hour (configurable)
- **Invalidation**: Cache is cleared when roles or permissions are updated

## Usage Examples

### Assigning .manage Permission

```python
# Assign a role with .manage permission
await rbac_service.assign_role(AssignRoleRequest(
    user_id="user123",
    role_id="teacher",  # This role has student.manage permission
    branch_id="branch456"
))
```

### Checking Permissions

```python
# User with student.manage can do all these:
can_create = await rbac_service.check_permission(user_id, "student.create")  # ✅ True
can_read = await rbac_service.check_permission(user_id, "student.read")      # ✅ True
can_update = await rbac_service.check_permission(user_id, "student.update")  # ✅ True
can_delete = await rbac_service.check_permission(user_id, "student.delete")  # ✅ True
can_export = await rbac_service.check_permission(user_id, "student.export")  # ✅ True
```

### Using in Routes

```python
from app.utils.dynamic_rbac import PermissionChecker

@router.post("/students/")
async def create_student(
    student_data: StudentCreate,
    current_user: dict = Depends(
        PermissionChecker(permissions=["student.create"])
    )
):
    # Users with student.manage will pass this check
    # because .manage includes .create
    ...
```

## Benefits

1. **Simplified Role Management**: Assign one `.manage` permission instead of 14 individual permissions
2. **Consistent Access**: Ensures users with management rights have all necessary CRUD operations
3. **Flexibility**: Can still assign individual permissions (e.g., `student.read` only) for restricted access
4. **Maintainability**: Adding new actions is centralized in one function
5. **Performance**: Expansion happens once and is cached

## Resource Coverage

The following resources support `.manage` permission expansion:

- Students (`student.manage`)
- Teachers (`teacher.manage`)
- Classes (`class.manage`)
- Payments (`payment.manage`)
- Fees (`fee.manage`)
- Attendance (`attendance.manage`)
- Grades (`grade.manage`)
- Exams (`exam.manage`)
- Subjects (`subject.manage`)
- Grade Levels (`grade_level.manage`)
- Calendar (`calendar.manage`)
- Timetable (`timetable.manage`)
- Notifications (`notification.manage`)
- Communication (`communication.manage`)
- Discipline (`discipline.manage`)
- Parents (`parent.manage`)
- Receipts (`receipt.manage`)
- Question Bank (`question_bank.manage`)
- Uploads (`upload.manage`)
- Backups (`backup.manage`)
- System Settings (`system_settings.manage`)
- Monitoring (`monitoring.manage`)
- Users (`user.manage`)
- Branches (`branch.manage`)
- RBAC (`rbac.manage`)
- Reports (`report.manage`)
- Inventory (`inventory.manage`)
- Messages (`message.manage`)
- Enrollments (`enrollment.manage`)
- Academic Years (`academic_year.manage`)
- And more...

## Testing

Run the test script to verify `.manage` permission expansion:

```bash
python3 test_manage_permissions.py
python3 test_manage_crud_access.py
```

## Statistics

For a superadmin user:
- **Base Permissions**: 402
- **After .manage Expansion**: 595+
- **Number of .manage Permissions**: 35
- **Average Expansion**: ~14 permissions per `.manage` permission
- **Expansion Factor**: ~1.48x (48% more permissions)

## Configuration

To modify which actions are included in `.manage` expansion, edit:

`/app/utils/dynamic_rbac.py` - `expand_manage_permissions()` function:

```python
common_actions = ['create', 'read', 'update', 'delete', 'export', 'import']
extended_actions = ['approve', 'reject', 'generate', 'send']
view_scopes = ['view_all', 'view_own', 'view_branch']
```

## Best Practices

1. **Use .manage for Admin Roles**: Grant `.manage` to users who need full control
2. **Use Specific Permissions for Restricted Access**: Grant `student.read` only for view-only users
3. **Combine with Branch Context**: `.manage` works with branch-specific roles
4. **Test After Changes**: Run test scripts after modifying expansion rules
5. **Clear Cache After Updates**: Cache is auto-cleared when permissions/roles change

## Troubleshooting

### User Can't Access Despite Having .manage

1. Check permission cache:
   ```python
   await rbac_service.invalidate_user_cache(user_id)
   ```

2. Verify role assignment:
   ```python
   roles = await rbac_service.get_user_roles(user_id)
   ```

3. Check permission expansion:
   ```python
   from app.utils.dynamic_rbac import expand_manage_permissions
   expanded = expand_manage_permissions(["student.manage"])
   print(expanded)
   ```

### Expansion Not Working

1. Verify the expansion function is called:
   - Check `get_current_user_permissions()` in `dynamic_rbac.py` (line 180)
   - Check `check_permission()` in `rbac_service.py` (line 567)

2. Check backend logs for errors

3. Test with the provided test scripts

## Migration Notes

If migrating from static RBAC:
1. Old admin roles had individual permissions listed
2. New system uses `.manage` permissions
3. Both approaches work simultaneously
4. Gradually transition to `.manage` for cleaner role definitions
