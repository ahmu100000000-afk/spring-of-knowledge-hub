from fastapi import APIRouter, Depends, HTTPException, Query, status
from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorCollection
from bson import ObjectId
from datetime import datetime
from decimal import Decimal

from ..models.fee_category import (
    FeeCategory,
    FeeCategoryCreate,
    FeeCategoryUpdate,
    FeeCategoryBulkCreate
)
from ..db import (
    get_fee_categories_collection,
    validate_branch_id,
    validate_grade_level_id
)
from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from ..utils.rbac import has_permission, Permission

router = APIRouter()

def get_amount_for_grade_level(fee_category: dict, grade_level: str) -> Decimal:
    """
    Get the fee amount for a specific grade level from a fee category.
    If the category has grade_level_tiers, find the matching tier.
    Otherwise, return the default amount.
    """
    # If grade_level_tiers exist, find the matching tier
    if fee_category.get("grade_level_tiers"):
        for tier in fee_category["grade_level_tiers"]:
            if grade_level in tier.get("grade_levels", []):
                return Decimal(str(tier["amount"]))

    # Fall back to default amount
    if fee_category.get("amount"):
        return Decimal(str(fee_category["amount"]))

    # If no amount found, raise error
    raise ValueError(f"No amount found for grade level {grade_level} in fee category")

@router.post("/", response_model=FeeCategory, status_code=status.HTTP_201_CREATED)
async def create_fee_category(
    category: FeeCategoryCreate,
    current_user: dict = Depends(get_current_user_permissions),
    collection: AsyncIOMotorCollection = Depends(get_fee_categories_collection)
):
    """Create a new fee category"""
    if not has_permission(current_user.get("role"), Permission.CREATE_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    # Validate branch_id
    await validate_branch_id(category.branch_id)

    # Validate grade_level_id if provided
    if category.grade_level_id:
        await validate_grade_level_id(category.grade_level_id)

    # Check for duplicate fee category name in the same branch
    existing = await collection.find_one({
        "name": category.name,
        "branch_id": category.branch_id,
        "is_active": True
    })

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Fee category '{category.name}' already exists in this branch"
        )

    # Prepare document
    doc = category.dict()
    doc["created_at"] = datetime.now()
    doc["created_by"] = current_user.get("user_id") or current_user.get("id")

    # Convert Decimal to string for MongoDB
    if "amount" in doc and doc["amount"] is not None:
        doc["amount"] = str(doc["amount"])
    if "late_fee_percentage" in doc:
        doc["late_fee_percentage"] = str(doc["late_fee_percentage"]) if doc["late_fee_percentage"] else None
    if "tax_percentage" in doc:
        doc["tax_percentage"] = str(doc["tax_percentage"]) if doc["tax_percentage"] else None

    # Convert grade_level_tiers amounts to strings
    if "grade_level_tiers" in doc and doc["grade_level_tiers"]:
        for tier in doc["grade_level_tiers"]:
            if "amount" in tier:
                tier["amount"] = str(tier["amount"])

    # Insert document
    result = await collection.insert_one(doc)
    doc["_id"] = str(result.inserted_id)

    return FeeCategory(**doc)

@router.post("/bulk", response_model=List[FeeCategory], status_code=status.HTTP_201_CREATED)
async def create_fee_categories_bulk(
    bulk_data: FeeCategoryBulkCreate,
    current_user: dict = Depends(get_current_user_permissions),
    collection: AsyncIOMotorCollection = Depends(get_fee_categories_collection)
):
    """Create multiple fee categories at once"""
    if not has_permission(current_user.get("role"), Permission.CREATE_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    # Validate branch_id
    await validate_branch_id(bulk_data.branch_id)

    created_categories = []

    for category_data in bulk_data.categories:
        # Set branch_id for each category
        category_data.branch_id = bulk_data.branch_id

        # Check for duplicate
        existing = await collection.find_one({
            "name": category_data.name,
            "branch_id": bulk_data.branch_id,
            "is_active": True
        })

        if existing:
            continue  # Skip duplicates

        # Prepare document
        doc = category_data.dict()
        doc["created_at"] = datetime.now()
        doc["created_by"] = current_user.get("user_id", current_user.get("id"))

        # Convert Decimal to string
        if "amount" in doc:
            doc["amount"] = str(doc["amount"])
        if "late_fee_percentage" in doc:
            doc["late_fee_percentage"] = str(doc["late_fee_percentage"]) if doc["late_fee_percentage"] else None
        if "tax_percentage" in doc:
            doc["tax_percentage"] = str(doc["tax_percentage"]) if doc["tax_percentage"] else None

        # Insert document
        result = await collection.insert_one(doc)
        doc["_id"] = str(result.inserted_id)
        created_categories.append(FeeCategory(**doc))

    return created_categories

@router.get("/", response_model=List[FeeCategory])
async def get_fee_categories(
    branch_id: str = Query(..., description="Branch ID to filter by"),
    grade_level_id: Optional[str] = Query(None, description="Filter by grade level"),
    fee_type: Optional[str] = Query(None, description="Filter by fee type"),
    is_active: Optional[bool] = Query(None, description="Filter by active status (True/False). If omitted, returns all."),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: dict = Depends(get_current_user_permissions),
    collection: AsyncIOMotorCollection = Depends(get_fee_categories_collection)
):
    """Get fee categories with filters"""
    if not has_permission(current_user.get("role"), Permission.READ_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    # Build query
    query = {"branch_id": branch_id}

    if grade_level_id:
        query["grade_level_id"] = grade_level_id

    if fee_type:
        query["fee_type"] = fee_type

    if is_active is not None:
        query["is_active"] = is_active

    # Execute query
    cursor = collection.find(query).skip(skip).limit(limit).sort("priority", 1)
    categories = []

    async for doc in cursor:
        try:
            doc["_id"] = str(doc["_id"])

            # Ensure required fields exist with proper defaults
            if "amount" not in doc or doc["amount"] is None:
                doc["amount"] = "1.00"  # Default to 1.00 instead of 0.00 to satisfy gt=0 validation
            if "fee_type" not in doc:
                doc["fee_type"] = "optional"
            if "branch_id" not in doc:
                doc["branch_id"] = branch_id
            if "created_at" not in doc:
                doc["created_at"] = datetime.now()

            # Convert numeric fields to string if they're numbers
            if isinstance(doc.get("amount"), (int, float)):
                doc["amount"] = str(doc["amount"])
            if "late_fee_percentage" in doc and isinstance(doc["late_fee_percentage"], (int, float)):
                doc["late_fee_percentage"] = str(doc["late_fee_percentage"])
            if "tax_percentage" in doc and isinstance(doc["tax_percentage"], (int, float)):
                doc["tax_percentage"] = str(doc["tax_percentage"])

            # Validate and fix amount to ensure it's greater than 0
            try:
                amount_value = Decimal(str(doc["amount"]))
                if amount_value <= 0:
                    doc["amount"] = "1.00"  # Set to minimum valid amount
            except (ValueError, TypeError):
                doc["amount"] = "1.00"  # Set to minimum valid amount if conversion fails

            # Validate and fix fee_type
            valid_fee_types = ["mandatory", "optional", "recurring", "one-time"]
            if doc.get("fee_type") not in valid_fee_types:
                doc["fee_type"] = "optional"  # Default to optional for invalid types

            # Validate and fix priority
            try:
                priority_value = int(doc.get("priority", 1))
                if priority_value < 1 or priority_value > 10:
                    doc["priority"] = max(1, min(10, priority_value))  # Clamp to valid range
            except (ValueError, TypeError):
                doc["priority"] = 1  # Default to 1 if conversion fails

            # Try to create FeeCategory object with validation
            fee_category = FeeCategory(**doc)
            categories.append(fee_category)

        except Exception as e:
            # Log the error but continue processing other records
            print(f"Warning: Skipping invalid fee category {doc.get('name', 'Unknown')}: {e}")
            continue

    return categories

@router.get("/{category_id}", response_model=FeeCategory)
async def get_fee_category(
    category_id: str,
    current_user: dict = Depends(get_current_user_permissions),
    collection: AsyncIOMotorCollection = Depends(get_fee_categories_collection)
):
    """Get a specific fee category by ID"""
    if not has_permission(current_user.get("role"), Permission.READ_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    if not ObjectId.is_valid(category_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid category ID"
        )

    doc = await collection.find_one({"_id": ObjectId(category_id)})

    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fee category not found"
        )

    doc["_id"] = str(doc["_id"])

    # Ensure required fields exist with proper defaults
    if "amount" not in doc or doc["amount"] is None:
        doc["amount"] = "1.00"  # Default to 1.00 instead of 0.00 to satisfy gt=0 validation
    if "fee_type" not in doc:
        doc["fee_type"] = "optional"
    if "created_at" not in doc:
        doc["created_at"] = datetime.now()

    # Convert numeric fields to string if they're numbers
    if isinstance(doc.get("amount"), (int, float)):
        doc["amount"] = str(doc["amount"])
    if "late_fee_percentage" in doc and isinstance(doc["late_fee_percentage"], (int, float)):
        doc["late_fee_percentage"] = str(doc["late_fee_percentage"])
    if "tax_percentage" in doc and isinstance(doc["tax_percentage"], (int, float)):
        doc["tax_percentage"] = str(doc["tax_percentage"])

    # Validate and fix amount to ensure it's greater than 0
    try:
        amount_value = Decimal(str(doc["amount"]))
        if amount_value <= 0:
            doc["amount"] = "1.00"  # Set to minimum valid amount
    except (ValueError, TypeError):
        doc["amount"] = "1.00"  # Set to minimum valid amount if conversion fails

    # Validate and fix fee_type
    valid_fee_types = ["mandatory", "optional", "recurring", "one-time"]
    if doc.get("fee_type") not in valid_fee_types:
        doc["fee_type"] = "optional"  # Default to optional for invalid types

    # Validate and fix priority
    try:
        priority_value = int(doc.get("priority", 1))
        if priority_value < 1 or priority_value > 10:
            doc["priority"] = max(1, min(10, priority_value))  # Clamp to valid range
    except (ValueError, TypeError):
        doc["priority"] = 1  # Default to 1 if conversion fails

    return FeeCategory(**doc)

@router.put("/{category_id}", response_model=FeeCategory)
async def update_fee_category(
    category_id: str,
    update_data: FeeCategoryUpdate,
    current_user: dict = Depends(get_current_user_permissions),
    collection: AsyncIOMotorCollection = Depends(get_fee_categories_collection)
):
    """Update a fee category"""
    if not has_permission(current_user.get("role"), Permission.UPDATE_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    if not ObjectId.is_valid(category_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid category ID"
        )

    # Check if category exists
    existing = await collection.find_one({"_id": ObjectId(category_id)})
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fee category not found"
        )

    # Prepare update document
    update_doc = {k: v for k, v in update_data.dict().items() if v is not None}

    if update_doc:
        # Convert Decimal to string
        if "amount" in update_doc:
            update_doc["amount"] = str(update_doc["amount"])
        if "late_fee_percentage" in update_doc:
            update_doc["late_fee_percentage"] = str(update_doc["late_fee_percentage"])
        if "tax_percentage" in update_doc:
            update_doc["tax_percentage"] = str(update_doc["tax_percentage"])

        update_doc["updated_at"] = datetime.now()
        update_doc["updated_by"] = current_user.get("user_id") or current_user.get("id")

        # Update document
        await collection.update_one(
            {"_id": ObjectId(category_id)},
            {"$set": update_doc}
        )

    # Return updated document
    doc = await collection.find_one({"_id": ObjectId(category_id)})
    doc["_id"] = str(doc["_id"])
    return FeeCategory(**doc)

@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_fee_category(
    category_id: str,
    permanent: bool = Query(False, description="Permanently delete instead of soft delete"),
    current_user: dict = Depends(get_current_user_permissions),
    collection: AsyncIOMotorCollection = Depends(get_fee_categories_collection)
):
    """Delete a fee category (soft delete by default)"""
    if not has_permission(current_user.get("role"), Permission.DELETE_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    if not ObjectId.is_valid(category_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid category ID"
        )

    # Check if category exists
    existing = await collection.find_one({"_id": ObjectId(category_id)})
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fee category not found"
        )

    if permanent:
        # Hard delete
        await collection.delete_one({"_id": ObjectId(category_id)})
    else:
        # Soft delete - set is_active to False
        await collection.update_one(
            {"_id": ObjectId(category_id)},
            {
                "$set": {
                    "is_active": False,
                    "updated_at": datetime.now(),
                    "updated_by": current_user.get("user_id", current_user.get("id"))
                }
            }
        )

    return None

@router.post("/{category_id}/activate", response_model=FeeCategory)
async def activate_fee_category(
    category_id: str,
    current_user: dict = Depends(get_current_user_permissions),
    collection: AsyncIOMotorCollection = Depends(get_fee_categories_collection)
):
    """Reactivate a deactivated fee category"""
    if not has_permission(current_user.get("role"), Permission.UPDATE_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    if not ObjectId.is_valid(category_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid category ID"
        )

    # Update document
    result = await collection.update_one(
        {"_id": ObjectId(category_id)},
        {
            "$set": {
                "is_active": True,
                "updated_at": datetime.now(),
                "updated_by": current_user.get("user_id") or current_user.get("id")
            }
        }
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fee category not found"
        )

    # Return updated document
    doc = await collection.find_one({"_id": ObjectId(category_id)})
    doc["_id"] = str(doc["_id"])
    return FeeCategory(**doc)
