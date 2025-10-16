#!/usr/bin/env python3
"""
Fix timetable router RBAC permission checks and add missing endpoints.

This script will be used as a reference for the manual fixes needed.
"""

# Permission check pattern to use (similar to notifications.py):
PERMISSION_CHECK_PATTERN = """
    user_permissions = set(current_user.get('permissions', []))

    can_{action} = any(perm in user_permissions for perm in [
        'timetable.{action}',
        'timetable.manage'
    ])

    # Superadmin always has access
    if current_user.get('role') in ['superadmin', 'super_admin']:
        can_{action} = True

    if not can_{action}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to {action} timetable"
        )
"""

# Endpoints that need permission fixes:
ENDPOINTS_TO_FIX = [
    {
        "method": "POST",
        "path": "/time-slots",
        "function": "create_time_slot",
        "action": "create",
        "line": 38
    },
    {
        "method": "POST",
        "path": "/entries",
        "function": "create_timetable_entry",
        "action": "create",
        "line": 77
    },
    {
        "method": "POST",
        "path": "/entries/bulk",
        "function": "create_bulk_timetable_entries",
        "action": "create",
        "line": 142
    },
    {
        "method": "PATCH",
        "path": "/conflicts/{conflict_id}/resolve",
        "function": "resolve_conflict",
        "action": "update",
        "line": 374
    },
    {
        "method": "POST",
        "path": "/rooms",
        "function": "create_room",
        "action": "create",
        "line": 404
    },
    {
        "method": "POST",
        "path": "/substitutions",
        "function": "create_substitution",
        "action": "create",
        "line": 450
    },
    {
        "method": "POST",
        "path": "/sync-to-calendar",
        "function": "sync_timetable_to_calendar",
        "action": "update",
        "line": 499
    }
]

# Missing endpoints to add:
MISSING_ENDPOINTS = """
# UPDATE endpoints
@router.patch("/time-slots/{slot_id}", response_model=TimeSlot)
async def update_time_slot(
    slot_id: str,
    time_slot: TimeSlotCreate,
    current_user: User = Depends(get_current_user_permissions)
):
    '''Update a time slot'''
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
            detail="Insufficient permissions to update time slots"
        )

    # Check if time slot exists
    existing = await db.time_slots.find_one({"_id": ObjectId(slot_id)})
    if not existing:
        raise HTTPException(status_code=404, detail="Time slot not found")

    # Prepare update
    now = datetime.utcnow()
    doc = time_slot.dict()
    doc["updated_at"] = now

    await db.time_slots.update_one(
        {"_id": ObjectId(slot_id)},
        {"$set": doc}
    )

    updated = await db.time_slots.find_one({"_id": ObjectId(slot_id)})
    return TimeSlot(id=str(updated["_id"]), **updated)


@router.patch("/entries/{entry_id}", response_model=TimetableEntry)
async def update_timetable_entry(
    entry_id: str,
    entry: TimetableEntryCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user_permissions)
):
    '''Update a timetable entry with conflict detection'''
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
            detail="Insufficient permissions to update timetable entries"
        )

    # Check if entry exists
    existing = await db.timetable_entries.find_one({"_id": ObjectId(entry_id)})
    if not existing:
        raise HTTPException(status_code=404, detail="Timetable entry not found")

    # Prepare update
    now = datetime.utcnow()
    doc = entry.dict()
    doc.update({
        "updated_at": now,
        "last_modified_by": str(current_user.get("user_id")),
        "_id": entry_id  # For conflict detection
    })

    # Detect conflicts before updating
    conflicts = await conflict_detector.detect_entry_conflicts(doc, db)
    if conflicts:
        for conflict in conflicts:
            await db.timetable_conflicts.insert_one(conflict.dict())

        critical_conflicts = [c for c in conflicts if c.severity == "critical"]
        if critical_conflicts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Critical conflicts detected: {[c.description for c in critical_conflicts]}"
            )

    # Update entry
    await db.timetable_entries.update_one(
        {"_id": ObjectId(entry_id)},
        {"$set": doc}
    )

    updated = await db.timetable_entries.find_one({"_id": ObjectId(entry_id)})
    entry_obj = TimetableEntry(id=str(updated["_id"]), **updated)

    # Notify about conflicts
    if conflicts:
        background_tasks.add_task(
            _notify_timetable_conflicts,
            conflicts,
            current_user.get("user_id")
        )

    return entry_obj


# DELETE endpoints
@router.delete("/time-slots/{slot_id}")
async def delete_time_slot(
    slot_id: str,
    current_user: User = Depends(get_current_user_permissions)
):
    '''Delete a time slot (soft delete)'''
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
            detail="Insufficient permissions to delete time slots"
        )

    # Check if time slot exists
    existing = await db.time_slots.find_one({"_id": ObjectId(slot_id)})
    if not existing:
        raise HTTPException(status_code=404, detail="Time slot not found")

    # Check if time slot is in use
    in_use = await db.timetable_entries.find_one({"time_slot_id": slot_id})
    if in_use:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete time slot that is in use by timetable entries"
        )

    # Soft delete by marking as inactive
    await db.time_slots.update_one(
        {"_id": ObjectId(slot_id)},
        {"$set": {"is_active": False, "updated_at": datetime.utcnow()}}
    )

    return {"message": "Time slot deleted successfully"}


@router.delete("/entries/{entry_id}")
async def delete_timetable_entry(
    entry_id: str,
    current_user: User = Depends(get_current_user_permissions)
):
    '''Delete a timetable entry'''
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

    # Delete related conflicts
    await db.timetable_conflicts.delete_many({
        "affected_entries": entry_id
    })

    return {"message": "Timetable entry deleted successfully"}


# SUBSTITUTION management endpoints
@router.get("/substitutions", response_model=List[Substitution])
async def list_substitutions(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user_permissions)
):
    '''List substitutions with pagination'''
    user_permissions = set(current_user.get('permissions', []))

    can_read = any(perm in user_permissions for perm in [
        'timetable.read',
        'timetable.manage'
    ])

    if current_user.get('role') in ['superadmin', 'super_admin']:
        can_read = True

    if not can_read:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to view substitutions"
        )

    query = {}

    # Teachers can only see their own substitutions
    if current_user.get("role") == "teacher":
        query["$or"] = [
            {"created_by": current_user["user_id"]},
            {"substitute_teacher_id": current_user["user_id"]}
        ]

    if status:
        query["status"] = status

    subs = await db.substitutions.find(query).skip(skip).limit(limit).sort("created_at", -1).to_list(limit)
    return [Substitution(id=str(sub["_id"]), **sub) for sub in subs]


@router.patch("/substitutions/{sub_id}/approve")
async def approve_substitution(
    sub_id: str,
    current_user: User = Depends(get_current_user_permissions)
):
    '''Approve a substitution request'''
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
            detail="Insufficient permissions to approve substitutions"
        )

    # Check if substitution exists
    existing = await db.substitutions.find_one({"_id": ObjectId(sub_id)})
    if not existing:
        raise HTTPException(status_code=404, detail="Substitution not found")

    if existing["status"] != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot approve substitution with status: {existing['status']}"
        )

    # Update status
    await db.substitutions.update_one(
        {"_id": ObjectId(sub_id)},
        {"$set": {
            "status": "approved",
            "approved_by": current_user["user_id"],
            "approved_at": datetime.utcnow()
        }}
    )

    return {"message": "Substitution approved successfully"}
"""

print("✅ Reference script created for timetable RBAC fixes")
print()
print("This script contains:")
print("  - Permission check patterns")
print("  - List of 7 endpoints that need permission fixes")
print("  - Missing UPDATE endpoints (time-slots, entries)")
print("  - Missing DELETE endpoints (time-slots, entries)")
print("  - Missing substitution management endpoints (list, approve)")
print()
print("These will be applied to app/routers/timetable.py")
