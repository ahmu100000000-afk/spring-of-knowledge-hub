from typing import List, Any
from fastapi import APIRouter, Depends, HTTPException, status
from bson import ObjectId
from datetime import datetime

from ..db import get_grade_levels_collection
from ..models.grade_level import GradeLevelCreate, GradeLevel
from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from ..models.user import User

router = APIRouter()

@router.post("/", response_model=GradeLevel)
async def create_grade_level(
    grade_level_in: GradeLevelCreate,
    coll: Any = Depends(get_grade_levels_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    print(f"DEBUG: Grade level creation endpoint reached!")
    print(f"DEBUG: Current user: {current_user}")

    # Only admin and superadmin can create grade levels
    user_role = current_user.get("role")
    allowed_roles = ["admin", "superadmin", "superadmin", "super_admin"]
    if user_role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Only admin can create grade levels. Current role: {user_role}, allowed: {allowed_roles}"
        )
    
    # Determine branch_id - use from request if provided, otherwise use user's branch
    branch_id = grade_level_in.branch_id or current_user.get("branch_id")

    # For non-admin users, ensure they have a branch assigned
    if not branch_id and current_user.get("role") not in ["superadmin", "superadmin", "super_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User must be assigned to a branch"
        )

    # For superadmin, if no branch_id is provided, they can create global grade levels
    # This allows flexibility for superadmin users
    if not branch_id and current_user.get("role") not in ["superadmin", "superadmin", "super_admin"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Branch ID must be specified for grade level creation"
        )

    now = datetime.utcnow()
    doc = grade_level_in.dict(exclude={'branch_id'})  # Exclude branch_id from the original dict
    doc["created_at"] = now
    doc["updated_at"] = now
    if branch_id:  # Only set branch_id if it exists
        doc["branch_id"] = branch_id
    
    result = await coll.insert_one(doc)
    return GradeLevel(id=str(result.inserted_id), **doc)

@router.get("/", response_model=List[GradeLevel])
async def list_grade_levels(
    coll: Any = Depends(get_grade_levels_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    # Build query based on user role
    query = {}
    
    if current_user.get("role") in ["superadmin", "superadmin", "super_admin"]:
        # Superadmin sees all grade levels
        pass
    else:
        # Regular users see only their branch's grade levels
        branch_id = current_user.get("branch_id")
        if not branch_id:
            return []  # No branch = no data
        query["branch_id"] = branch_id
    
    items: List[GradeLevel] = []
    async for g in coll.find(query):
        items.append(GradeLevel(
            id=str(g["_id"]),
            grade=g.get("grade"),
            max_capacity=g.get("max_capacity"),
            current_enrollment=g.get("current_enrollment"),
            branch_id=g.get("branch_id"),
            academic_year=g.get("academic_year"),
            created_at=g.get("created_at"),
            updated_at=g.get("updated_at"),
        ))
    return items

@router.get("/{grade_level_id}", response_model=GradeLevel)
async def get_grade_level(
    grade_level_id: str,
    coll: Any = Depends(get_grade_levels_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    g = await coll.find_one({"_id": ObjectId(grade_level_id)})
    if not g:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="GradeLevel not found")
    return GradeLevel(
        id=grade_level_id,
        grade=g.get("grade"),
        max_capacity=g.get("max_capacity"),
        current_enrollment=g.get("current_enrollment"),
        branch_id=g.get("branch_id"),
        academic_year=g.get("academic_year"),
        created_at=g.get("created_at"),
        updated_at=g.get("updated_at"),
    )

@router.put("/{grade_level_id}", response_model=GradeLevel)
async def update_grade_level(
    grade_level_id: str,
    grade_level_in: GradeLevelCreate,
    coll: Any = Depends(get_grade_levels_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    now = datetime.utcnow()
    update_data = grade_level_in.dict()
    update_data["updated_at"] = now
    res = await coll.update_one({"_id": ObjectId(grade_level_id)}, {"$set": update_data})
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="GradeLevel not found")
    g = await coll.find_one({"_id": ObjectId(grade_level_id)})
    return GradeLevel(
        id=grade_level_id,
        grade=g.get("grade"),
        max_capacity=g.get("max_capacity"),
        current_enrollment=g.get("current_enrollment"),
        branch_id=g.get("branch_id"),
        academic_year=g.get("academic_year"),
        created_at=g.get("created_at"),
        updated_at=g.get("updated_at"),
    )

@router.delete("/{grade_level_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_grade_level(
    grade_level_id: str,
    coll: Any = Depends(get_grade_levels_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    await coll.delete_one({"_id": ObjectId(grade_level_id)})
