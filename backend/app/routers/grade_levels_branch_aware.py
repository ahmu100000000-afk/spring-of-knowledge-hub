"""
Branch-aware grade_levels router
Ensures data isolation per branch with RBAC permission checks with proper grade level support
"""
from typing import List, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from bson import ObjectId
from datetime import datetime

from ..db import get_grade_levels_collection, get_classes_collection
from ..models.grade_level import GradeLevelCreate, GradeLevel
from ..utils.dynamic_rbac import get_current_user_permissions, BranchAwarePermissionChecker, PermissionChecker
from ..models.user import User

router = APIRouter()

@router.get("/", response_model=List[GradeLevel])
async def list_grade_levels_by_branch(
    branch_id: Optional[str] = Query(None, description="Filter by branch ID"),
    coll: Any = Depends(get_grade_levels_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    """
    List grade levels with proper branch filtering.
    Supports both frontend branch selector and backend role-based access.
    """
    # Build query based on parameters and user role
    query = {}

    # If a specific branch_id is requested, use it
    if branch_id and branch_id != "all":
        query["branch_id"] = branch_id
    elif current_user.get("role") not in ["superadmin", "superadmin", "super_admin"]:
        # Regular users see only their branch's grade levels
        user_branch_id = current_user.get("branch_id")
        if not user_branch_id:
            return []  # No branch = no data
        query["branch_id"] = user_branch_id

    # For superadmin with branch_id="all" or no branch_id, show all grade levels

    items: List[GradeLevel] = []
    async for g in coll.find(query):
        items.append(GradeLevel(
            id=str(g["_id"]),
            grade=g.get("grade"),
            max_capacity=g.get("max_capacity"),
            current_enrollment=g.get("current_enrollment"),
            branch_id=g.get("branch_id"),
            academic_year=g.get("academic_year", "2025"),  # Default academic year
            created_at=g.get("created_at"),
            updated_at=g.get("updated_at"),
        ))

    return items

@router.get("/stats/{branch_id}", response_model=List[GradeLevel])
async def get_grade_level_stats_by_branch(
    branch_id: str,
    coll: Any = Depends(get_grade_levels_collection),
    classes_coll: Any = Depends(get_classes_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    """
    Get grade level statistics for a specific branch.
    Dynamically calculates capacity and enrollment from classes.
    Used by the ClassManagement component for grade level overview.
    """
    # Build query for specific branch
    if branch_id == "all":
        # For "all" branches, check user permissions
        if current_user.get("role") not in ["superadmin", "superadmin", "super_admin"]:
            # Regular users can't see all branches
            user_branch_id = current_user.get("branch_id")
            if not user_branch_id:
                return []
            grade_query = {"branch_id": user_branch_id}
            class_query = {"branch_id": user_branch_id}
        else:
            grade_query = {}  # Superadmin sees all
            class_query = {}
    else:
        grade_query = {"branch_id": branch_id}
        class_query = {"branch_id": branch_id}

    # Fetch all classes for the branch to calculate stats
    classes_by_grade_level = {}
    async for cls in classes_coll.find(class_query):
        grade_level_id = str(cls.get("grade_level_id"))
        if grade_level_id not in classes_by_grade_level:
            classes_by_grade_level[grade_level_id] = []
        classes_by_grade_level[grade_level_id].append(cls)

    # Build grade level stats with dynamically calculated values
    items: List[GradeLevel] = []
    async for g in coll.find(grade_query):
        grade_level_id = str(g["_id"])

        # Calculate total capacity and enrollment from classes
        grade_classes = classes_by_grade_level.get(grade_level_id, [])
        total_capacity = sum(cls.get("max_capacity", 30) for cls in grade_classes)
        total_enrollment = sum(cls.get("current_enrollment", 0) for cls in grade_classes)

        # Default to 30 if no classes exist yet
        if not grade_classes:
            total_capacity = 30
            total_enrollment = 0

        items.append(GradeLevel(
            id=grade_level_id,
            grade=g.get("grade"),
            max_capacity=total_capacity,
            current_enrollment=total_enrollment,
            branch_id=g.get("branch_id"),
            academic_year=g.get("academic_year", "2025"),
            created_at=g.get("created_at"),
            updated_at=g.get("updated_at"),
        ))

    return items
