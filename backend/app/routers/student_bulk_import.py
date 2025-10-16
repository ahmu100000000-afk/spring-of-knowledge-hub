from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status, Query
from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorCollection
from datetime import datetime
import json

from ..models.student_bulk_import import (
    BulkStudentImportRequest,
    BulkStudentImportResult,
    StudentImportValidationError
)
from ..utils.student_bulk_import_handler import StudentBulkImportHandler
from ..db import (
    get_student_collection,
    get_classes_collection,
    get_branches_collection,
    get_db
)
from ..utils.dynamic_rbac import get_current_user_permissions
from ..utils.audit_logger import get_audit_logger

router = APIRouter()

async def get_bulk_imports_collection():
    """Get bulk imports collection"""
    from ..db import get_student_bulk_imports_collection
    db = get_db()
    return get_student_bulk_imports_collection(db)

@router.post("/bulk-import", response_model=BulkStudentImportResult, status_code=status.HTTP_201_CREATED)
async def bulk_import_students(
    file: UploadFile = File(...),
    import_request: str = Form(...),  # JSON string
    current_user: dict = Depends(get_current_user_permissions),
    students_collection: AsyncIOMotorCollection = Depends(get_student_collection),
    classes_collection: AsyncIOMotorCollection = Depends(get_classes_collection),
    branches_collection: AsyncIOMotorCollection = Depends(get_branches_collection),
    bulk_imports_collection: AsyncIOMotorCollection = Depends(get_bulk_imports_collection)
):
    """Bulk import students with duplicate prevention and validation"""

    # Check permissions
    user_permissions = set(current_user.get('permissions', []))
    user_role = current_user.get('role', '')

    # Allow either student.create or student.manage (which expands to include create)
    if 'student.create' not in user_permissions and 'student.manage' not in user_permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission 'student.create' or 'student.manage' required"
        )

    # Get user's branch or use provided branch for HQ roles
    user_branch_id = current_user.get("branch_id")
    can_create_any_branch = (
        'student.create_any_branch' in user_permissions or
        user_role in ['superadmin', 'super_admin']
    )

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
        import_req = BulkStudentImportRequest(**import_data)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid import request format: {str(e)}"
        )

    # Validate branch permissions
    if not can_create_any_branch:
        if user_branch_id != import_req.branch_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only import students to your assigned branch"
            )

    # Validate branch exists
    try:
        from bson import ObjectId
        if ObjectId.is_valid(import_req.branch_id):
            branch = await branches_collection.find_one({"_id": ObjectId(import_req.branch_id)})
        else:
            branch = await branches_collection.find_one({"_id": import_req.branch_id})

        if not branch:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Branch not found: {import_req.branch_id}"
            )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid branch ID: {import_req.branch_id}"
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
    handler = StudentBulkImportHandler(
        students_collection=students_collection,
        bulk_imports_collection=bulk_imports_collection,
        classes_collection=classes_collection,
        branches_collection=branches_collection
    )

    try:
        result = await handler.process_file(
            file_content=file_content,
            filename=file.filename,
            import_request=import_req,
            user_id=current_user.get("user_id") or current_user.get("id")
        )

        # Log audit event
        try:
            audit_logger = get_audit_logger()
            await audit_logger.log_event(
                action="student_bulk_import",
                resource_type="bulk_import",
                resource_id=result.id,
                user_id=current_user['user_id'],
                details={
                    "filename": file.filename,
                    "total_items": result.total_items,
                    "successful_imports": result.successful_imports,
                    "failed_imports": result.failed_imports,
                    "branch_id": import_req.branch_id,
                    "validate_only": import_req.validate_only,
                    "status": result.status
                },
                success=result.failed_imports == 0
            )
        except Exception as e:
            print(f"Audit logging failed: {e}")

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
    students_collection: AsyncIOMotorCollection = Depends(get_student_collection),
    classes_collection: AsyncIOMotorCollection = Depends(get_classes_collection),
    branches_collection: AsyncIOMotorCollection = Depends(get_branches_collection),
    bulk_imports_collection: AsyncIOMotorCollection = Depends(get_bulk_imports_collection)
):
    """Get the status of a bulk import operation"""

    # Check permissions
    user_permissions = set(current_user.get('permissions', []))
    if 'student.read' not in user_permissions and 'student.manage' not in user_permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission 'student.read' or 'student.manage' required"
        )

    handler = StudentBulkImportHandler(
        students_collection=students_collection,
        bulk_imports_collection=bulk_imports_collection,
        classes_collection=classes_collection,
        branches_collection=branches_collection
    )

    result = await handler.get_import_status(import_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Import not found"
        )

    # Check branch access permissions
    user_role = current_user.get('role', '')
    can_view_all_branches = (
        'student.view_all_branches' in user_permissions or
        user_role in ['superadmin', 'super_admin']
    )

    if not can_view_all_branches:
        user_branch_id = current_user.get("branch_id")
        if result.get("branch_id") != user_branch_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view imports for your branch"
            )

    return result

@router.get("/bulk-import-history")
async def get_import_history(
    branch_id: Optional[str] = Query(None, description="Filter by branch ID"),
    limit: int = Query(50, ge=1, le=500),
    skip: int = Query(0, ge=0),
    current_user: dict = Depends(get_current_user_permissions),
    students_collection: AsyncIOMotorCollection = Depends(get_student_collection),
    classes_collection: AsyncIOMotorCollection = Depends(get_classes_collection),
    branches_collection: AsyncIOMotorCollection = Depends(get_branches_collection),
    bulk_imports_collection: AsyncIOMotorCollection = Depends(get_bulk_imports_collection)
):
    """Get bulk import history for a branch"""

    # Check permissions
    user_permissions = set(current_user.get('permissions', []))
    if 'student.read' not in user_permissions and 'student.manage' not in user_permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission 'student.read' or 'student.manage' required"
        )

    # Determine which branch to query
    user_role = current_user.get('role', '')
    can_view_all_branches = (
        'student.view_all_branches' in user_permissions or
        user_role in ['superadmin', 'super_admin']
    )

    if can_view_all_branches and branch_id:
        # HQ users can view any branch if specified
        target_branch_id = branch_id
    elif can_view_all_branches and not branch_id:
        # HQ users can view all branches, but we need to return aggregated results
        # For now, return imports for all branches
        cursor = bulk_imports_collection.find({}).sort("created_at", -1).skip(skip).limit(limit)

        imports = []
        async for doc in cursor:
            doc["id"] = str(doc["_id"])
            del doc["_id"]
            imports.append(doc)

        return imports
    else:
        # Regular users can only view their branch's imports
        target_branch_id = current_user.get("branch_id")
        if not target_branch_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User must be assigned to a branch"
            )

    handler = StudentBulkImportHandler(
        students_collection=students_collection,
        bulk_imports_collection=bulk_imports_collection,
        classes_collection=classes_collection,
        branches_collection=branches_collection
    )

    return await handler.get_import_history(target_branch_id, limit, skip)

@router.get("/validate-csv")
async def validate_csv_structure():
    """Get the expected CSV/Excel structure for bulk student import"""

    return {
        "required_columns": [
            "First Name",
            "Grade Level"
        ],
        "recommended_columns": [
            "Father Name",
            "Grandfather Name",
            "Last Name",
            "Student ID",
            "Date of Birth",
            "Gender",
            "Phone",
            "Email",
            "Address",
            "Emergency Contact Name",
            "Emergency Contact Phone",
            "Admission Date"
        ],
        "optional_columns": [
            "Mother Name",
            "Class ID",
            "Status"
        ],
        "duplicate_prevention": {
            "description": "Duplicate prevention is based on student identity fields",
            "identity_fields": ["First Name", "Father Name", "Grandfather Name"],
            "additional_check": "Student ID is also checked if provided",
            "scope": "Duplicate checking is performed within the same branch only"
        },
        "example_row": {
            "First Name": "Ahmed",
            "Father Name": "Mohammed",
            "Grandfather Name": "Abdullah",
            "Last Name": "Al-Rashid",
            "Student ID": "",  # Leave empty for auto-generation
            "Date of Birth": "2010-05-15",
            "Gender": "Male",
            "Grade Level": "5",
            "Class ID": "",  # Optional - existing class ID
            "Phone": "+966501234567",
            "Email": "parent@example.com",
            "Address": "123 Main Street, Riyadh",
            "Emergency Contact Name": "Father",
            "Emergency Contact Phone": "+966501234567",
            "Admission Date": "2023-09-01",
            "Status": "Active"
        },
        "supported_grade_levels": [
            "KG", "PreKG", "Prep", "Nursery",
            "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12",
            "First", "Second", "Third", "Fourth", "Fifth", "Sixth",
            "Seventh", "Eighth", "Ninth", "Tenth", "Eleventh", "Twelfth"
        ],
        "supported_genders": ["Male", "Female", "M", "F"],
        "date_formats": ["YYYY-MM-DD", "DD/MM/YYYY", "MM/DD/YYYY"],
        "file_formats": [".csv", ".xlsx"],
        "validation_rules": {
            "required_fields": ["First Name", "Grade Level"],
            "identity_check": "First Name + Father Name + Grandfather Name",
            "student_id_check": "Optional but checked if provided",
            "branch_isolation": "Duplicates are only checked within the same branch"
        }
    }

@router.delete("/bulk-import/{import_id}")
async def delete_import_record(
    import_id: str,
    current_user: dict = Depends(get_current_user_permissions),
    bulk_imports_collection: AsyncIOMotorCollection = Depends(get_bulk_imports_collection)
):
    """Delete a bulk import record (admin only)"""

    # Check permissions - only admins can delete import records
    user_permissions = set(current_user.get('permissions', []))
    user_role = current_user.get('role', '')

    can_delete_imports = (
        'student.delete_any_branch' in user_permissions or
        user_role in ['superadmin', 'super_admin']
    )

    if not can_delete_imports:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin permission required to delete import records"
        )

    # Check if import exists
    try:
        from bson import ObjectId
        if ObjectId.is_valid(import_id):
            import_record = await bulk_imports_collection.find_one({"_id": ObjectId(import_id)})
        else:
            import_record = await bulk_imports_collection.find_one({"_id": import_id})

        if not import_record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Import record not found"
            )

        # Check branch access for non-superadmin
        if user_role not in ['superadmin', 'super_admin']:
            user_branch_id = current_user.get("branch_id")
            if import_record.get("branch_id") != user_branch_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You can only delete import records for your branch"
                )

        # Delete the import record
        if ObjectId.is_valid(import_id):
            result = await bulk_imports_collection.delete_one({"_id": ObjectId(import_id)})
        else:
            result = await bulk_imports_collection.delete_one({"_id": import_id})

        if result.deleted_count == 0:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to delete import record"
            )

        # Log audit event
        try:
            audit_logger = get_audit_logger()
            await audit_logger.log_event(
                action="student_bulk_import_deleted",
                resource_type="bulk_import",
                resource_id=import_id,
                user_id=current_user['user_id'],
                details={
                    "import_id": import_id,
                    "branch_id": import_record.get("branch_id"),
                    "status": import_record.get("status"),
                    "total_items": import_record.get("total_items"),
                    "successful_imports": import_record.get("successful_imports")
                },
                success=True
            )
        except Exception as e:
            print(f"Audit logging failed: {e}")

        return {"message": "Import record deleted successfully"}

    except Exception as e:
        if isinstance(e, HTTPException):
            raise
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete import record: {str(e)}"
        )