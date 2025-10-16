# Security Remediation Plan

**Date:** October 9, 2025
**Issue:** 77 endpoints missing proper RBAC permission checks

---

## Executive Summary

**Security Audit Results:**
- ✅ **77%** of endpoints (379/492) are properly protected
- ❌ **15.7%** of endpoints (77/492) lack permission checks
- 🔴 **0 TRUE CRITICAL** issues (the 2 flagged are actually protected with `is_superadmin()`)
- 🟠 **70 HIGH** priority issues (branch-aware routers)
- 🟡 **7 MEDIUM** priority issues

**Main Problem:**
The 14 `*_branch_aware.py` router files implement branch filtering but lack permission checks. They rely on branch-level data isolation without enforcing WHO can access the data.

---

## Detailed Analysis

### Branch-Aware Routers (70 endpoints - HIGH PRIORITY)

These files have a generic CRUD pattern but NO permission checks:

1. `academic_calendar_branch_aware.py` - 5 endpoints
2. `attendance_branch_aware.py` - 5 endpoints
3. `classes_branch_aware.py` - 5 endpoints
4. `communication_branch_aware.py` - 5 endpoints
5. `discipline_branch_aware.py` - 5 endpoints
6. `exam_results_branch_aware.py` - 5 endpoints
7. `exams_branch_aware.py` - 5 endpoints
8. `fees_branch_aware.py` - 5 endpoints
9. `grade_levels_branch_aware.py` - 5 endpoints
10. `inventory_branch_aware.py` - 5 endpoints
11. `notifications_branch_aware.py` - 5 endpoints
12. `reports_branch_aware.py` - 5 endpoints
13. `students_branch_aware.py` - 5 endpoints
14. `subjects_branch_aware.py` - 5 endpoints
15. `teachers_branch_aware.py` - 5 endpoints

**Pattern:** Each has:
- `GET /` - List all (branch-filtered)
- `GET /{item_id}` - Get one (branch-filtered)
- `POST /` - Create (branch-assigned)
- `PUT /{item_id}` - Update (branch-filtered)
- `DELETE /{item_id}` - Delete (branch-filtered)

**Current Protection:** Branch filtering only (data isolation)
**Missing:** Permission/role checks (authorization)

---

## Recommended Solution

### Option 1: Add Permission Checks to Branch-Aware Routers (RECOMMENDED)

**Pros:**
- Proper RBAC enforcement
- Granular control
- Follows security best practices

**Cons:**
- Requires adding ~10 new permissions
- More code changes

**Implementation:**
1. Add new permissions for each resource (see below)
2. Create a `BranchAwarePermissionChecker` utility
3. Update all 14 router files with permission checks
4. Add permissions to appropriate roles
5. Update MongoDB

### Option 2: Use Dynamic RBAC with Auto-Permission

**Pros:**
- Less code
- Automatic permission inference

**Cons:**
- Less explicit
- Harder to audit

### Option 3: Role-Based Access (Quick Fix)

**Pros:**
- Quickest to implement
- No new permissions needed

**Cons:**
- Less flexible
- Not following RBAC pattern

---

## Permissions to Add (Option 1)

### Currently Missing from Permission Enum:

```python
# Calendar
CALENDAR_CREATE = "calendar.create"
CALENDAR_READ = "calendar.read"
CALENDAR_UPDATE = "calendar.update"
CALENDAR_DELETE = "calendar.delete"
CALENDAR_MANAGE = "calendar.manage"

# Timetable
TIMETABLE_CREATE = "timetable.create"
TIMETABLE_READ = "timetable.read"
TIMETABLE_UPDATE = "timetable.update"
TIMETABLE_DELETE = "timetable.delete"
TIMETABLE_MANAGE = "timetable.manage"

# Subject
SUBJECT_CREATE = "subject.create"
SUBJECT_READ = "subject.read"
SUBJECT_UPDATE = "subject.update"
SUBJECT_DELETE = "subject.delete"
SUBJECT_MANAGE = "subject.manage"

# Teacher (CREATE/UPDATE/DELETE)
TEACHER_CREATE = "teacher.create"
TEACHER_UPDATE = "teacher.update"
TEACHER_DELETE = "teacher.delete"
TEACHER_MANAGE = "teacher.manage"

# Communication
COMMUNICATION_CREATE = "communication.create"
COMMUNICATION_READ = "communication.read"
COMMUNICATION_UPDATE = "communication.update"
COMMUNICATION_DELETE = "communication.delete"
COMMUNICATION_MANAGE = "communication.manage"

# Discipline
DISCIPLINE_CREATE = "discipline.create"
DISCIPLINE_READ = "discipline.read"
DISCIPLINE_UPDATE = "discipline.update"
DISCIPLINE_DELETE = "discipline.delete"
DISCIPLINE_MANAGE = "discipline.manage"

# Inventory
INVENTORY_CREATE = "inventory.create"
INVENTORY_READ = "inventory.read"
INVENTORY_UPDATE = "inventory.update"
INVENTORY_DELETE = "inventory.delete"
INVENTORY_MANAGE = "inventory.manage"

# Fee
FEE_CREATE = "fee.create"
FEE_READ = "fee.read"
FEE_UPDATE = "fee.update"
FEE_DELETE = "fee.delete"
FEE_MANAGE = "fee.manage"

# Report
REPORT_CREATE = "report.create"
REPORT_READ = "report.read"
REPORT_EXPORT = "report.export"
REPORT_MANAGE = "report.manage"
```

**Total New Permissions:** ~40 individual permissions + ~10 .manage permissions = **50 permissions**

---

## Implementation Plan

### Phase 1: Add Missing Permissions (2-3 hours)
1. ✅ Add ~50 new permissions to `app/utils/rbac.py`
2. ✅ Update role mappings (HQ_ADMIN, BRANCH_ADMIN, etc.)
3. ✅ Test permission expansion logic

### Phase 2: Create Utility (30 minutes)
1. ✅ Create `BranchAwarePermissionChecker` class
2. ✅ Simplify permission checking for branch-aware routers

### Phase 3: Fix Branch-Aware Routers (4-5 hours)
1. ✅ Update all 14 `*_branch_aware.py` files
2. ✅ Add permission checks to each CRUD operation
3. ✅ Test each router

### Phase 4: Update Database (30 minutes)
1. ✅ Add 50 new permissions to MongoDB
2. ✅ Update role permissions in MongoDB
3. ✅ Verify all roles have correct permissions

### Phase 5: Testing (2 hours)
1. ✅ Test each endpoint with different roles
2. ✅ Verify branch filtering still works
3. ✅ Verify unauthorized access is blocked

**Total Estimated Time:** 9-11 hours

---

## Alternative: Quick Win Approach

If 50 new permissions seems like too many, we can use a hybrid approach:

### Hybrid Solution (RECOMMENDED FOR NOW)

1. **Add only .manage permissions** (~10 permissions)
2. **Use existing pattern** where `.manage` grants all CRUD
3. **Add simple role checks** for branch-aware routers

**Benefits:**
- Only 10 new permissions instead of 50
- Simpler to implement
- Still provides security
- Can refine later

**Implementation:**
```python
# In each branch-aware router, add:
from app.utils.dynamic_rbac import PermissionChecker

# For create/update/delete operations:
current_user: dict = Depends(PermissionChecker([
    f"{resource}.manage",  # Admin can do anything
    f"{resource}.{action}"  # Or specific permission
]))
```

---

## Risk Assessment

### Current Risk Level: **MEDIUM-HIGH**

**Why not CRITICAL:**
- Branch filtering provides data isolation
- Authentication is working
- Most critical operations (payments, users) ARE protected

**Why still HIGH:**
- 70 endpoints can be accessed by ANY authenticated user
- No role/permission enforcement
- Potential for unauthorized data access within a branch

### After Remediation: **LOW**

All endpoints will have proper RBAC enforcement.

---

## Rollout Strategy

### Phase 1 (Week 1): Critical & High Priority
1. Add .manage permissions (10 permissions)
2. Fix branch-aware routers with .manage checks
3. Test thoroughly

### Phase 2 (Week 2): Medium Priority
1. Add granular permissions if needed
2. Refine role assignments
3. Add missing individual CRUD permissions

### Phase 3 (Week 3): Polish
1. Audit again
2. Fix any remaining issues
3. Document permission requirements

---

## Next Steps

**IMMEDIATE (Today):**
1. Review this plan
2. Decide on approach (50 permissions vs 10 .manage permissions)
3. Create task list for implementation

**THIS WEEK:**
1. Add permissions to code
2. Fix branch-aware routers
3. Update MongoDB
4. Test changes

**NEXT WEEK:**
1. Deploy to staging
2. Full security audit
3. Deploy to production

---

## Appendix: Example Implementation

### Before (Unprotected):
```python
@router.post("/", response_model=Subject)
async def create_subject(
    subject: SubjectCreate,
    current_user: dict = Depends(get_current_user_dep)
):
    # No permission check - any authenticated user can create!
    ...
```

### After (Protected):
```python
@router.post("/", response_model=Subject)
async def create_subject(
    subject: SubjectCreate,
    current_user: dict = Depends(PermissionChecker(["subject.manage", "subject.create"]))
):
    # Now requires subject.manage OR subject.create permission
    ...
```

---

## Conclusion

While 77% protection is good, the 70 unprotected endpoints in branch-aware routers represent a significant security gap. The hybrid approach (10 .manage permissions) provides a good balance between security and implementation effort.

**Recommendation:** Proceed with hybrid approach - add 10 .manage permissions and secure all branch-aware routers within 1 week.
