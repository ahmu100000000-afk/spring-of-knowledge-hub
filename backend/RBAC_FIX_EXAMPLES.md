# RBAC Fix Examples - Before and After

## Example 1: Simple Create Endpoint

### Before
```python
@router.post("/time-slots", response_model=TimeSlot)
async def create_time_slot(
    time_slot: TimeSlotCreate,
    current_user: User = Depends(get_current_user_permissions)
):
    """Create a new time slot"""
    user_permissions = set(current_user.get('permissions', []))

    can_create = any(perm in user_permissions for perm in [
        'timetable.create',
        'timetable.manage'
    ])

    # Superadmin always has access
    if current_user.get('role') in ['superadmin', 'super_admin']:
        can_create = True

    if not can_create:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to create time slots"
        )

    # Get user's branch
    branch_id = current_user.get("branch_id")
    if not branch_id and current_user.get("role") not in ["superadmin", "superadmin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User must be assigned to a branch"
        )

    # ... rest of logic
```

### After
```python
@router.post("/time-slots", response_model=TimeSlot)
async def create_time_slot(
    time_slot: TimeSlotCreate,
    current_user: User = Depends(PermissionChecker(["timetable.create"]))
):
    """Create a new time slot"""
    # Permission check is now handled by PermissionChecker dependency

    # Get user's branch (branch filtering still needed!)
    branch_id = current_user.get("branch_id")
    if not branch_id and current_user.get("role") not in ["superadmin", "superadmin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User must be assigned to a branch"
        )

    # ... rest of logic
```

**Changes:**
- ✅ Replaced `get_current_user_permissions` with `PermissionChecker(["timetable.create"])`
- ✅ Removed 13 lines of manual permission checking
- ✅ Kept branch filtering logic
- ✅ Function body is now cleaner and focused on business logic

---

## Example 2: Update Endpoint

### Before
```python
@router.patch("/rooms/{room_id}", response_model=Room)
async def update_room(
    room_id: str,
    room: RoomCreate,
    current_user: User = Depends(get_current_user_permissions)
):
    """Update a room"""
    user_permissions = set(current_user.get('permissions', []))

    can_update = any(perm in user_permissions for perm in [
        'timetable.update',
        'timetable.manage'
    ])

    if current_user.get('role') in ['superadmin', 'super_admin']:
        can_update = True

    if not can_update:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to update rooms"
        )

    # Check if room exists
    existing = await db.rooms.find_one({"_id": ObjectId(room_id)})
    if not existing:
        raise HTTPException(status_code=404, detail="Room not found")

    # ... update logic
```

### After
```python
@router.patch("/rooms/{room_id}", response_model=Room)
async def update_room(
    room_id: str,
    room: RoomCreate,
    current_user: User = Depends(PermissionChecker(["timetable.update"]))
):
    """Update a room"""

    # Check if room exists
    existing = await db.rooms.find_one({"_id": ObjectId(room_id)})
    if not existing:
        raise HTTPException(status_code=404, detail="Room not found")

    # ... update logic
```

**Changes:**
- ✅ Replaced dependency with `PermissionChecker(["timetable.update"])`
- ✅ Removed 13 lines of boilerplate permission checking
- ✅ Code is now much more readable

---

## Example 3: Delete Endpoint

### Before
```python
@router.delete("/entries/{entry_id}")
async def delete_timetable_entry(
    entry_id: str,
    current_user: User = Depends(get_current_user_permissions)
):
    """Delete a timetable entry"""
    user_permissions = set(current_user.get('permissions', []))

    can_delete = any(perm in user_permissions for perm in [
        'timetable.delete',
        'timetable.manage'
    ])

    if current_user.get('role') in ['superadmin', 'super_admin']:
        can_delete = True

    if not can_delete:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to delete timetable entries"
        )

    # Check if entry exists
    existing = await db.timetable_entries.find_one({"_id": ObjectId(entry_id)})
    if not existing:
        raise HTTPException(status_code=404, detail="Timetable entry not found")

    # Delete the entry
    await db.timetable_entries.delete_one({"_id": ObjectId(entry_id)})

    return {"message": "Timetable entry deleted successfully"}
```

### After
```python
@router.delete("/entries/{entry_id}")
async def delete_timetable_entry(
    entry_id: str,
    current_user: User = Depends(PermissionChecker(["timetable.delete"]))
):
    """Delete a timetable entry"""

    # Check if entry exists
    existing = await db.timetable_entries.find_one({"_id": ObjectId(entry_id)})
    if not existing:
        raise HTTPException(status_code=404, detail="Timetable entry not found")

    # Delete the entry
    await db.timetable_entries.delete_one({"_id": ObjectId(entry_id)})

    return {"message": "Timetable entry deleted successfully"}
```

**Changes:**
- ✅ Replaced dependency with `PermissionChecker(["timetable.delete"])`
- ✅ Removed 13 lines of permission checking
- ✅ Cleaner, more maintainable code

---

## Example 4: Academic Calendar Create

### Before
```python
@router.post("/academic-years", response_model=AcademicYear)
async def create_academic_year(
    academic_year_in: AcademicYearCreate,
    academic_years_coll: Any = Depends(get_academic_years_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    """Create a new academic year."""
    if current_user.get("role") not in ['super_admin', 'hq_admin', 'branch_admin']:
        raise HTTPException(status_code=403, detail="Not authorized to create academic years")

    # Sanitize input
    academic_year_data = sanitize_input(academic_year_in.dict(), [
        "name", "start_date", "end_date", "is_current", "branch_id", "description"
    ])

    # ... rest of logic
```

### After
```python
@router.post("/academic-years", response_model=AcademicYear)
async def create_academic_year(
    academic_year_in: AcademicYearCreate,
    academic_years_coll: Any = Depends(get_academic_years_collection),
    current_user: dict = Depends(PermissionChecker(["academic_calendar.create"])),
):
    """Create a new academic year."""

    # Sanitize input
    academic_year_data = sanitize_input(academic_year_in.dict(), [
        "name", "start_date", "end_date", "is_current", "branch_id", "description"
    ])

    # ... rest of logic
```

**Changes:**
- ✅ Replaced dependency with `PermissionChecker(["academic_calendar.create"])`
- ✅ Removed hardcoded role list checking
- ✅ Now uses proper permission-based access control

---

## Example 5: List Endpoint with Data Filtering (Keep Role Checks!)

### Before and After (NO CHANGE)
```python
@router.get("/substitutions", response_model=List[Substitution])
async def list_substitutions(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user_permissions)
):
    """List substitutions with pagination"""
    # NOTE: This endpoint uses get_current_user_permissions (not PermissionChecker)
    # because we need the role information for data filtering

    query = {}

    # Teachers can only see their own substitutions - THIS MUST STAY!
    if current_user.get("role") == "teacher":
        query["$or"] = [
            {"created_by": current_user["user_id"]},
            {"substitute_teacher_id": current_user["user_id"]}
        ]

    if status:
        query["status"] = status

    subs = await db.substitutions.find(query).skip(skip).limit(limit).sort("created_at", -1).to_list(limit)
    return [Substitution(id=str(sub["_id"]), **sub) for sub in subs]
```

**Why No Change?**
- ❌ DON'T replace with PermissionChecker
- ✅ Keep `get_current_user_permissions`
- ✅ Keep role-based data filtering
- ℹ️ Read/list endpoints usually don't need permission checks - branch/role filtering handles access

---

## Example 6: Branch Filtering (Keep Role Checks!)

### Before and After (NO CHANGE)
```python
@router.get("/entries", response_model=List[TimetableEntry])
async def list_timetable_entries(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    class_id: Optional[str] = Query(None),
    teacher_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user_permissions)
):
    """List timetable entries with filtering and pagination"""
    query = {}

    # Apply branch filtering - THIS MUST STAY!
    if current_user.get("role") not in ["superadmin", "superadmin"]:
        # Non-superadmin: use their assigned branch
        user_branch_id = current_user.get("branch_id")
        if user_branch_id:
            query["branch_id"] = user_branch_id
    else:
        # Superadmin: use branch_id from query parameter if provided
        if branch_id:
            query["branch_id"] = branch_id

    # ... rest of logic
```

**Why No Change?**
- ❌ DON'T replace role checks
- ✅ This is branch filtering, not permission checking
- ✅ Essential for data isolation between branches
- ℹ️ Superadmins can see all branches, regular users see only their branch

---

## Summary of Changes Per File

### timetable.py (15 endpoints)
- Lines removed: ~195 lines of boilerplate permission checking
- Lines added: 0 (just dependency changes)
- Net reduction: ~195 lines
- Improved readability: Significant

### classes.py (1 endpoint)
- Lines removed: ~8 lines
- Net reduction: ~8 lines

### academic_calendar.py (3 endpoints)
- Lines removed: ~24 lines
- Net reduction: ~24 lines

### grade_levels_branch_aware.py (0 endpoints)
- No changes needed (only branch filtering present)

## Total Impact So Far
- **Endpoints Fixed:** 19
- **Lines Removed:** ~227 lines of boilerplate
- **Improved Maintainability:** High
- **Reduced Complexity:** High
- **Consistency:** All endpoints now use same permission checking pattern

## Files Remaining
See RBAC_HARDCODED_ROLE_FIX_SUMMARY.md for the complete list of remaining files.

## Quick Reference

### Change This:
```python
current_user: dict = Depends(get_current_user_permissions)

# Then in function body:
if current_user.get("role") not in ["admin", "superadmin"]:
    raise HTTPException(status_code=403, detail="Not authorized")
```

### To This:
```python
current_user: dict = Depends(PermissionChecker(["resource.action"]))

# No permission check needed in function body!
```

### But Keep This:
```python
# Branch filtering
if current_user.get("role") not in ["superadmin", "super_admin"]:
    query["branch_id"] = current_user.get("branch_id")

# Role-based data access
if current_user.get("role") == "teacher":
    query["teacher_id"] = current_user.get("teacher_id")
```
