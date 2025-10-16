# Permission Reference Guide

## Permission Naming Convention

Format: `resource.action`

## Complete Permission List

### Class Management
- `class.create` - Create new classes
- `class.update` - Modify existing classes
- `class.delete` - Delete classes

### Student Management
- `student.create` - Add new students
- `student.update` - Modify student information
- `student.delete` - Remove students

### Teacher Management
- `teacher.create` - Add new teachers
- `teacher.update` - Modify teacher information
- `teacher.delete` - Remove teachers

### Subject Management
- `subject.create` - Create new subjects
- `subject.update` - Modify existing subjects
- `subject.delete` - Delete subjects

### Attendance Management
- `attendance.create` - Mark attendance
- `attendance.update` - Modify attendance records

### Exam Management
- `exam.create` - Create exams
- `exam.update` - Modify exams
- `exam.delete` - Delete exams
- `exam.grade` - Grade exams/add results

### Payment Management
- `payment.create` - Process new payments
- `payment.update` - Modify payment records
- `payment.view` - View payment information

### Branch Management
- `branch.create` - Create new branches
- `branch.update` - Modify branch information
- `branch.delete` - Delete branches

### Inventory Management
- `inventory.create` - Add inventory items
- `inventory.update` - Modify inventory records
- `inventory.delete` - Remove inventory items

### Report Management
- `report.read` - View/generate reports
- `report.create` - Create custom reports

### Timetable Management
- `timetable.create` - Create timetable entries
- `timetable.read` - View timetables
- `timetable.update` - Modify timetable entries
- `timetable.delete` - Delete timetable entries
- `timetable.manage` - Full timetable management access

### Academic Calendar Management
- `academic_calendar.create` - Create calendar events
- `academic_calendar.update` - Modify calendar events
- `academic_calendar.delete` - Delete calendar events

### RBAC Management (Special Handling)
- `rbac.manage` - Manage roles and permissions
- `user.create` - Create new users
- `user.update` - Modify user information
- `user.delete` - Delete users

## Usage in Code

### Endpoint Protection

```python
from ..utils.dynamic_rbac import PermissionChecker

@router.post("/classes")
async def create_class(
    class_data: ClassCreate,
    current_user: dict = Depends(PermissionChecker(["class.create"]))
):
    # Permission check is automatically handled by PermissionChecker
    # current_user will only be available if user has the permission
    pass
```

### Multiple Permissions (OR logic)

```python
@router.post("/special-operation")
async def special_operation(
    current_user: dict = Depends(PermissionChecker(["operation.manage", "admin.full_access"]))
):
    # User needs ANY ONE of the listed permissions
    pass
```

### Branch-Aware Permissions

```python
from ..utils.dynamic_rbac import BranchAwarePermissionChecker

@router.post("/branch-resource")
async def create_branch_resource(
    resource_data: ResourceCreate,
    current_user: dict = Depends(BranchAwarePermissionChecker(["resource.create"]))
):
    # Checks permission AND branch access
    pass
```

## Role to Permission Mapping

### Super Admin
Should have ALL permissions (managed through role hierarchy)

### Branch Admin
Typical permissions:
- All class, student, teacher, subject operations within their branch
- All attendance, exam, payment operations within their branch
- All inventory operations within their branch
- All timetable operations within their branch
- All academic_calendar operations within their branch
- report.read, report.create

### Teacher
Typical permissions:
- student.update (limited to their classes)
- attendance.create, attendance.update (limited to their classes)
- exam.create, exam.update, exam.grade (limited to their subjects)
- timetable.read (view their own timetable)

### Receptionist/Front Desk
Typical permissions:
- student.create, student.update
- payment.create, payment.view
- report.read

### Accountant
Typical permissions:
- payment.create, payment.update, payment.view
- report.read, report.create (financial reports)

## Database Structure

Permissions should be stored in the database:

```javascript
{
  _id: ObjectId("..."),
  name: "class.create",
  description: "Permission to create new classes",
  resource: "class",
  action: "create",
  created_at: ISODate("..."),
  updated_at: ISODate("...")
}
```

Roles reference permissions:

```javascript
{
  _id: ObjectId("..."),
  name: "branch_admin",
  permissions: ["class.create", "class.update", "class.delete", ...],
  branch_id: "...",  // null for system-wide roles
  created_at: ISODate("..."),
  updated_at: ISODate("...")
}
```

## Testing Permissions

```python
# Example test
def test_permission_check():
    # Test user WITH permission
    response = client.post(
        "/api/classes",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=class_data
    )
    assert response.status_code == 200

    # Test user WITHOUT permission
    response = client.post(
        "/api/classes",
        headers={"Authorization": f"Bearer {teacher_token}"},
        json=class_data
    )
    assert response.status_code == 403
```

## Migration Notes

When migrating from hardcoded roles to permissions:

1. **Identify the operation** - What is the endpoint doing? (create, update, delete, etc.)
2. **Identify the resource** - What is being operated on? (class, student, etc.)
3. **Combine as `resource.action`** - e.g., `class.create`
4. **Replace dependency** - Change from `get_current_user_permissions` to `PermissionChecker(["resource.action"])`
5. **Remove manual checks** - Delete the manual role checking logic from the function body
6. **Keep data filtering** - Keep any role-based data filtering (branch checks, teacher checks, etc.)
7. **Test thoroughly** - Ensure the endpoint still works correctly

## Common Patterns

### Create Operations
```python
current_user: dict = Depends(PermissionChecker(["resource.create"]))
```

### Update Operations
```python
current_user: dict = Depends(PermissionChecker(["resource.update"]))
```

### Delete Operations
```python
current_user: dict = Depends(PermissionChecker(["resource.delete"]))
```

### Read/List Operations (Usually no permission check)
```python
current_user: dict = Depends(get_current_user_permissions)
# Then apply branch filtering based on user's role and branch
```

## Important Notes

1. **Read operations** typically don't need permission checks - branch filtering handles access control
2. **Branch filtering** should remain in the code even after permission checks are added
3. **Superadmin bypass** is handled automatically by PermissionChecker
4. **Multiple permissions** in PermissionChecker use OR logic (user needs any one)
5. **Permission checks fail with 403** - PermissionChecker raises HTTPException(403) automatically
