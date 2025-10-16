from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime

class BulkStudentImportItem(BaseModel):
    """Individual student import item"""
    row_index: int
    student_data: Dict[str, Any]
    success: bool
    error: Optional[str] = None
    student_id: Optional[str] = None

class BulkStudentImportRequest(BaseModel):
    """Request for bulk student import"""
    branch_id: str = Field(..., description="Branch ID where students will be imported")
    academic_year: Optional[str] = Field(None, description="Academic year for the import")
    validate_only: bool = Field(False, description="If True, only validate without creating records")
    notes: Optional[str] = Field(None, description="Optional notes for the import")

class BulkStudentImportResult(BaseModel):
    """Result of bulk student import operation"""
    id: str
    total_items: int
    successful_imports: int
    failed_imports: int
    validation_errors: List[Dict[str, Any]]
    import_summary: Dict[str, Any]
    status: str
    created_at: datetime
    processed_at: Optional[datetime] = None
    branch_id: str
    created_by: Optional[str] = None

class StudentDuplicateInfo(BaseModel):
    """Information about duplicate student found"""
    duplicate_type: str  # "identity" or "student_id"
    existing_students: List[Dict[str, Any]]
    identity_key: Optional[str] = None
    existing_student_id: Optional[str] = None

class StudentImportValidationError(BaseModel):
    """Validation error for student import"""
    row: int
    error: str
    field: Optional[str] = None
    is_duplicate: bool = False
    duplicate_info: Optional[StudentDuplicateInfo] = None