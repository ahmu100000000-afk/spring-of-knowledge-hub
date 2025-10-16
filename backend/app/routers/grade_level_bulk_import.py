from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorCollection
from datetime import datetime
from decimal import Decimal
import json

from ..models.grade_level_fee_rate import (
    GradeLevelFeeRate,
    GradeLevelFeeRateCreate,
    GradeLevelFeeRateUpdate,
    BulkPaymentImportRequest,
    BulkPaymentImportResult
)
from ..utils.grade_level_bulk_import_handler import GradeLevelBulkImportHandler
from ..db import (
    get_students_collection,
    get_payments_collection,
    get_fee_categories_collection,
    get_db
)
from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from ..utils.rbac import has_permission, Permission

router = APIRouter()

async def get_grade_rates_collection():
    """Get grade-level fee rates collection"""
    db = get_db()
    return db.grade_level_fee_rates

async def get_bulk_imports_collection():
    """Get bulk imports collection"""
    db = get_db()
    return db.grade_level_bulk_imports

# Grade-level fee rates management

@router.post("/grade-rates", response_model=GradeLevelFeeRate, status_code=status.HTTP_201_CREATED)
async def create_grade_rate(
    rate: GradeLevelFeeRateCreate,
    current_user: dict = Depends(get_current_user_permissions),
    collection: AsyncIOMotorCollection = Depends(get_grade_rates_collection)
):
    """Create a new grade-level fee rate"""
    if not has_permission(current_user.get("role"), Permission.CREATE_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    # Check for duplicate rate for same grade range, branch, and academic year
    existing = await collection.find_one({
        "grade_range": rate.grade_range,
        "branch_id": rate.branch_id,
        "academic_year": rate.academic_year,
        "is_active": True
    })

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Fee rate for grade range '{rate.grade_range}' already exists for this branch and academic year"
        )

    # Prepare document
    doc = rate.dict()
    doc["created_at"] = datetime.now()
    doc["created_by"] = current_user.get("user_id") or current_user.get("id")

    # Convert Decimal to string for MongoDB
    doc["registration_fee"] = str(doc["registration_fee"])
    doc["quarterly_fee"] = str(doc["quarterly_fee"])

    # Insert document
    result = await collection.insert_one(doc)
    doc["_id"] = str(result.inserted_id)

    return GradeLevelFeeRate(**doc)

@router.get("/grade-rates", response_model=List[GradeLevelFeeRate])
async def get_grade_rates(
    branch_id: str,
    academic_year: Optional[str] = None,
    is_active: Optional[bool] = None,
    current_user: dict = Depends(get_current_user_permissions),
    collection: AsyncIOMotorCollection = Depends(get_grade_rates_collection)
):
    """Get grade-level fee rates for a branch"""
    print(f"🔍 Grade rates API called with: branch_id={branch_id}, academic_year={academic_year}, is_active={is_active}")
    print(f"👤 Current user role: {current_user.get('role')}")

    if not has_permission(current_user.get("role"), Permission.READ_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    # Build query
    query = {"branch_id": branch_id}
    if academic_year:
        query["academic_year"] = academic_year
    if is_active is not None:
        query["is_active"] = is_active

    print(f"📊 Grade rates query: {query}")

    # Execute query
    cursor = collection.find(query).sort("grade_range", 1)
    rates = []

    async for doc in cursor:
        print(f"📄 Found grade rate document: {doc}")
        doc["_id"] = str(doc["_id"])

        # Convert string amounts back to Decimal for Pydantic validation
        if "registration_fee" in doc and isinstance(doc["registration_fee"], str):
            doc["registration_fee"] = Decimal(doc["registration_fee"])
        if "quarterly_fee" in doc and isinstance(doc["quarterly_fee"], str):
            doc["quarterly_fee"] = Decimal(doc["quarterly_fee"])

        # Ensure optional fields exist for Pydantic validation
        if "updated_at" not in doc:
            doc["updated_at"] = None
        if "updated_by" not in doc:
            doc["updated_by"] = None

        rates.append(GradeLevelFeeRate(**doc))

    print(f"✅ Grade rates API returning {len(rates)} rates")
    return rates

@router.put("/grade-rates/{rate_id}", response_model=GradeLevelFeeRate)
async def update_grade_rate(
    rate_id: str,
    update_data: GradeLevelFeeRateUpdate,
    current_user: dict = Depends(get_current_user_permissions),
    collection: AsyncIOMotorCollection = Depends(get_grade_rates_collection)
):
    """Update a grade-level fee rate"""
    if not has_permission(current_user.get("role"), Permission.UPDATE_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    from bson import ObjectId

    if not ObjectId.is_valid(rate_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid rate ID"
        )

    # Check if rate exists
    existing = await collection.find_one({"_id": ObjectId(rate_id)})
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grade rate not found"
        )

    # Prepare update document
    update_doc = {k: v for k, v in update_data.dict().items() if v is not None}

    if update_doc:
        # Convert Decimal to string
        if "registration_fee" in update_doc:
            update_doc["registration_fee"] = str(update_doc["registration_fee"])
        if "quarterly_fee" in update_doc:
            update_doc["quarterly_fee"] = str(update_doc["quarterly_fee"])

        update_doc["updated_at"] = datetime.now()
        update_doc["updated_by"] = current_user.get("user_id") or current_user.get("id")

        # Update document
        await collection.update_one(
            {"_id": ObjectId(rate_id)},
            {"$set": update_doc}
        )

    # Return updated document
    doc = await collection.find_one({"_id": ObjectId(rate_id)})
    doc["_id"] = str(doc["_id"])

    # Convert string amounts back to Decimal for Pydantic validation
    if "registration_fee" in doc and isinstance(doc["registration_fee"], str):
        doc["registration_fee"] = Decimal(doc["registration_fee"])
    if "quarterly_fee" in doc and isinstance(doc["quarterly_fee"], str):
        doc["quarterly_fee"] = Decimal(doc["quarterly_fee"])

    # Ensure optional fields exist for Pydantic validation
    if "updated_at" not in doc:
        doc["updated_at"] = None
    if "updated_by" not in doc:
        doc["updated_by"] = None

    return GradeLevelFeeRate(**doc)

@router.delete("/grade-rates/{rate_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_grade_rate(
    rate_id: str,
    current_user: dict = Depends(get_current_user_permissions),
    collection: AsyncIOMotorCollection = Depends(get_grade_rates_collection)
):
    """Soft delete a grade-level fee rate"""
    if not has_permission(current_user.get("role"), Permission.DELETE_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    from bson import ObjectId

    if not ObjectId.is_valid(rate_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid rate ID"
        )

    # Soft delete - set is_active to False
    result = await collection.update_one(
        {"_id": ObjectId(rate_id)},
        {
            "$set": {
                "is_active": False,
                "updated_at": datetime.now(),
                "updated_by": current_user.get("user_id") or current_user.get("id")
            }
        }
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grade rate not found"
        )

# Bulk import endpoints

@router.post("/bulk-import", response_model=BulkPaymentImportResult)
async def bulk_import_payments(
    file: UploadFile = File(...),
    import_request: str = Form(...),  # JSON string
    current_user: dict = Depends(get_current_user_permissions),
    students_collection: AsyncIOMotorCollection = Depends(get_students_collection),
    payments_collection: AsyncIOMotorCollection = Depends(get_payments_collection),
    grade_rates_collection: AsyncIOMotorCollection = Depends(get_grade_rates_collection),
    fee_categories_collection: AsyncIOMotorCollection = Depends(get_fee_categories_collection),
    bulk_imports_collection: AsyncIOMotorCollection = Depends(get_bulk_imports_collection)
):
    """Bulk import payments with grade-level specific rates"""
    if not has_permission(current_user.get("role"), Permission.CREATE_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    # Validate file type
    allowed_extensions = ['.csv', '.xlsx']
    if not any(file.filename.lower().endswith(ext) for ext in allowed_extensions):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV and Excel (.xlsx) files are supported"
        )

    # Parse import request
    try:
        import_data = json.loads(import_request)
        import_req = BulkPaymentImportRequest(**import_data)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid import request format: {str(e)}"
        )

    # Read file content
    try:
        file_content = await file.read()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error reading file: {str(e)}"
        )

    # Initialize handler and process import
    handler = GradeLevelBulkImportHandler(
        students_collection=students_collection,
        payments_collection=payments_collection,
        grade_rates_collection=grade_rates_collection,
        fee_categories_collection=fee_categories_collection,
        bulk_imports_collection=bulk_imports_collection
    )

    try:
        result = await handler.process_file(
            file_content=file_content,
            filename=file.filename,
            import_request=import_req,
            user_id=current_user.get("user_id") or current_user.get("id")
        )
        return result
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Import processing failed: {str(e)}"
        )

@router.get("/bulk-import/{import_id}")
async def get_import_status(
    import_id: str,
    current_user: dict = Depends(get_current_user_permissions),
    students_collection: AsyncIOMotorCollection = Depends(get_students_collection),
    payments_collection: AsyncIOMotorCollection = Depends(get_payments_collection),
    grade_rates_collection: AsyncIOMotorCollection = Depends(get_grade_rates_collection),
    fee_categories_collection: AsyncIOMotorCollection = Depends(get_fee_categories_collection),
    bulk_imports_collection: AsyncIOMotorCollection = Depends(get_bulk_imports_collection)
):
    """Get the status of a bulk import operation"""
    if not has_permission(current_user.get("role"), Permission.READ_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    handler = GradeLevelBulkImportHandler(
        students_collection=students_collection,
        payments_collection=payments_collection,
        grade_rates_collection=grade_rates_collection,
        fee_categories_collection=fee_categories_collection,
        bulk_imports_collection=bulk_imports_collection
    )

    result = await handler.get_import_status(import_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Import not found"
        )

    return result

@router.get("/bulk-import-history")
async def get_import_history(
    branch_id: str,
    limit: int = 50,
    skip: int = 0,
    current_user: dict = Depends(get_current_user_permissions),
    students_collection: AsyncIOMotorCollection = Depends(get_students_collection),
    payments_collection: AsyncIOMotorCollection = Depends(get_payments_collection),
    grade_rates_collection: AsyncIOMotorCollection = Depends(get_grade_rates_collection),
    fee_categories_collection: AsyncIOMotorCollection = Depends(get_fee_categories_collection),
    bulk_imports_collection: AsyncIOMotorCollection = Depends(get_bulk_imports_collection)
):
    """Get bulk import history for a branch"""
    if not has_permission(current_user.get("role"), Permission.READ_PAYMENT):
        raise HTTPException(status_code=403, detail="Permission denied")

    handler = GradeLevelBulkImportHandler(
        students_collection=students_collection,
        payments_collection=payments_collection,
        grade_rates_collection=grade_rates_collection,
        fee_categories_collection=fee_categories_collection,
        bulk_imports_collection=bulk_imports_collection
    )

    return await handler.get_import_history(branch_id, limit, skip)


@router.get("/validate-csv")
async def validate_csv_structure():
    """Get the expected CSV/Excel structure for bulk import"""
    return {
        "required_columns": [
            "Student ID",
            "Grade"
        ],
        "optional_columns": [
            "Student Name",
            "Registration Fee",
            "Quarter Fee"
        ],
        "example_row": {
            "Student ID": "STU001",
            "Student Name": "John Doe",
            "Grade": "5",
            "Registration Fee": "",  # Leave empty to use grade-level rates
            "Quarter Fee": ""  # Leave empty to use grade-level rates
        },
        "supported_grade_levels": {
            "1-6": ["1", "2", "3", "4", "5", "6", "First", "Second", "Third", "Fourth", "Fifth", "Sixth"],
            "7-8": ["7", "8", "Seventh", "Eighth"],
            "9-10": ["9", "10", "Ninth", "Tenth"],
            "11-12": ["11", "12", "Eleventh", "Twelfth"],
            "kg-prep": ["KG", "PreKG", "Prep", "Nursery", "Kindergarten", "Preschool"]
        }
    }