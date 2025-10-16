from typing import List, Any
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from bson import ObjectId

from ..db import get_subjects_collection
from ..models.subject import SubjectCreate, Subject
from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from ..models.user import User

router = APIRouter()

@router.post("/", response_model=Subject)
async def create_subject(
    subject_in: SubjectCreate,
    coll: Any = Depends(get_subjects_collection),
    current_user: dict = Depends(PermissionChecker(["subject.create"])),
):
    # Permission check is now handled by PermissionChecker dependency
    
    # Get user's branch
    branch_id = current_user.get("branch_id")
    if not branch_id and current_user.get("role") not in ["superadmin", "superadmin", "super_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User must be assigned to a branch"
        )
    
    now = datetime.utcnow()
    # Map model fields to database fields
    doc = {
        "name": subject_in.subject_name,
        "code": subject_in.subject_code,
        "description": subject_in.description,
        "grade_levels": subject_in.grade_levels,
        "created_at": now,
        "updated_at": now,
        "branch_id": branch_id,  # Add branch filtering
        "is_active": True,
        "is_core": False
    }

    result = await coll.insert_one(doc)
    # Return with mapped fields
    return Subject(
        id=str(result.inserted_id),
        subject_name=subject_in.subject_name,
        subject_code=subject_in.subject_code,
        description=subject_in.description,
        grade_levels=subject_in.grade_levels,
        created_at=now
    )

@router.get("/", response_model=List[Subject])
async def list_subjects(
    coll: Any = Depends(get_subjects_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    # Build query based on user role
    query = {}

    if current_user.get("role") in ["superadmin", "superadmin", "super_admin"]:
        # Superadmin sees all subjects
        pass
    else:
        # Regular users see only their branch's subjects
        branch_id = current_user.get("branch_id")
        if not branch_id:
            return []  # No branch = no data
        query["branch_id"] = branch_id

    items: List[Subject] = []
    async for s in coll.find(query):
        # Map database fields to model fields with proper defaults
        doc = {
            "id": str(s["_id"]),
            "subject_name": s.get("name", s.get("subject_name", "Unknown Subject")),
            "subject_code": s.get("code", s.get("subject_code", "UNK")),
            "description": s.get("description"),
            "grade_levels": s.get("grade_levels", []),
            "created_at": s.get("created_at", datetime.utcnow())
        }
        items.append(Subject(**doc))
    return items

@router.get("/{subject_id}", response_model=Subject)
async def get_subject(
    subject_id: str,
    coll: Any = Depends(get_subjects_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    s = await coll.find_one({"_id": ObjectId(subject_id)})
    if not s:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")

    # Map database fields to model fields with proper defaults
    doc = {
        "id": subject_id,
        "subject_name": s.get("name", s.get("subject_name", "Unknown Subject")),
        "subject_code": s.get("code", s.get("subject_code", "UNK")),
        "description": s.get("description"),
        "grade_levels": s.get("grade_levels", []),
        "created_at": s.get("created_at", datetime.utcnow())
    }
    return Subject(**doc)

@router.put("/{subject_id}", response_model=Subject)
async def update_subject(
    subject_id: str,
    subject_in: SubjectCreate,
    coll: Any = Depends(get_subjects_collection),
    current_user: dict = Depends(PermissionChecker(["subject.update"])),
):
    # Map model fields to database fields for update
    update_doc = {
        "name": subject_in.subject_name,
        "code": subject_in.subject_code,
        "description": subject_in.description,
        "grade_levels": subject_in.grade_levels,
        "updated_at": datetime.utcnow()
    }

    res = await coll.update_one({"_id": ObjectId(subject_id)}, {"$set": update_doc})
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")

    # Get the updated subject to return with created_at
    updated_subject = await coll.find_one({"_id": ObjectId(subject_id)})
    return Subject(
        id=subject_id,
        subject_name=subject_in.subject_name,
        subject_code=subject_in.subject_code,
        description=subject_in.description,
        grade_levels=subject_in.grade_levels,
        created_at=updated_subject.get("created_at")
    )

@router.delete("/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subject(
    subject_id: str,
    coll: Any = Depends(get_subjects_collection),
    current_user: dict = Depends(PermissionChecker(["subject.delete"])),
):
    await coll.delete_one({"_id": ObjectId(subject_id)})
