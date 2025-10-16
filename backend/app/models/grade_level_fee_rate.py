from pydantic import BaseModel, Field
from typing import Optional, Literal, Dict, List
from datetime import datetime
from decimal import Decimal

class GradeLevelFeeRateBase(BaseModel):
    """Base model for grade-level specific fee rates"""
    grade_range: str = Field(..., description="Grade range (e.g., '1-6', '7-8', '9-10', '11-12', 'kg-prep')")
    branch_id: str = Field(..., description="Branch identifier")
    registration_fee: Decimal = Field(..., gt=0, description="Registration fee amount")
    quarterly_fee: Decimal = Field(..., gt=0, description="Quarterly fee amount")
    academic_year: str = Field(..., description="Academic year (e.g., '2024-2025')")
    is_active: bool = Field(default=True, description="Whether this rate is currently active")
    description: Optional[str] = Field(None, description="Optional description for this fee rate")

class GradeLevelFeeRateCreate(GradeLevelFeeRateBase):
    pass

class GradeLevelFeeRate(GradeLevelFeeRateBase):
    id: str = Field(..., alias="_id")
    created_at: datetime
    updated_at: Optional[datetime] = None
    created_by: Optional[str] = Field(None, description="User ID who created this rate")
    updated_by: Optional[str] = Field(None, description="User ID who last updated this rate")

    class Config:
        populate_by_name = True
        json_encoders = {
            Decimal: str
        }

class GradeLevelFeeRateUpdate(BaseModel):
    grade_range: Optional[str] = None
    registration_fee: Optional[Decimal] = Field(None, gt=0)
    quarterly_fee: Optional[Decimal] = Field(None, gt=0)
    academic_year: Optional[str] = None
    is_active: Optional[bool] = None
    description: Optional[str] = None

    class Config:
        json_encoders = {
            Decimal: str
        }

class BulkPaymentImportRequest(BaseModel):
    """Request model for bulk payment import with grade-level rates"""
    branch_id: str = Field(..., description="Target branch ID")
    academic_year: str = Field(..., description="Academic year for payments")
    payment_period: str = Field(..., description="Payment period (e.g., 'Q1 2024', 'Registration 2024')")
    fee_type: Literal["registration", "quarterly"] = Field(..., description="Type of fee being imported")
    due_date: str = Field(..., description="Payment due date in ISO format")
    validate_only: bool = Field(default=False, description="Only validate without creating payments")
    notes: Optional[str] = Field(None, description="Optional notes for this bulk import")

class BulkPaymentImportItem(BaseModel):
    """Individual payment item in bulk import"""
    student_id: str = Field(..., description="Student identifier")
    student_name: Optional[str] = Field(None, description="Student name for validation")
    grade_level: str = Field(..., description="Student's grade level")
    amount: Optional[Decimal] = Field(None, description="Override amount (if not using grade-level rates)")
    notes: Optional[str] = Field(None, description="Item-specific notes")

class BulkPaymentImportResult(BaseModel):
    """Result of bulk payment import operation"""
    id: str = Field(..., description="Import operation ID")
    total_items: int = Field(..., description="Total number of items processed")
    successful_imports: int = Field(..., description="Number of successful imports")
    failed_imports: int = Field(..., description="Number of failed imports")
    validation_errors: List[Dict] = Field(default_factory=list, description="List of validation errors")
    import_summary: Dict = Field(default_factory=dict, description="Summary statistics")
    status: Literal["pending", "processing", "completed", "completed_with_errors", "failed"] = Field(..., description="Import status")
    created_at: datetime = Field(..., description="When the import was created")
    processed_at: Optional[datetime] = Field(None, description="When the import was processed")
    branch_id: str = Field(..., description="Target branch ID")
    academic_year: str = Field(..., description="Academic year")
    created_by: str = Field(..., description="User who initiated the import")

class GradeRateMapping(BaseModel):
    """Mapping of grade levels to fee rates"""
    grade_1_6: GradeLevelFeeRate = Field(..., description="Rates for grades 1-6")
    grade_7_8: GradeLevelFeeRate = Field(..., description="Rates for grades 7-8")
    grade_9_10: GradeLevelFeeRate = Field(..., description="Rates for grades 9-10")
    grade_11_12: GradeLevelFeeRate = Field(..., description="Rates for grades 11-12")
    kg_prep: GradeLevelFeeRate = Field(..., description="Rates for KG/PreKG/Prep")

class BranchGradeRates(BaseModel):
    """Complete grade rate configuration for a branch"""
    branch_id: str = Field(..., description="Branch identifier")
    branch_name: str = Field(..., description="Branch name")
    academic_year: str = Field(..., description="Academic year")
    grade_rates: GradeRateMapping = Field(..., description="Grade-level rate mappings")
    last_updated: datetime = Field(..., description="Last update timestamp")

# Helper functions for grade level mapping
def get_grade_range_for_level(grade_level: str) -> str:
    """Map individual grade level to grade range"""
    grade_lower = grade_level.lower().strip()

    # Handle KG, PreKG, Prep levels
    if any(kg_term in grade_lower for kg_term in ['kg', 'preschool', 'prep', 'nursery', 'kindergarten']):
        return "kg-prep"

    # Extract numeric grade if possible
    grade_number = None
    for char in grade_level:
        if char.isdigit():
            grade_number = int(char)
            break

    if grade_number is None:
        # If we can't determine numeric grade, try text mapping
        grade_mappings = {
            'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5, 'sixth': 6,
            'seventh': 7, 'eighth': 8, 'ninth': 9, 'tenth': 10, 'eleventh': 11, 'twelfth': 12
        }
        for text, num in grade_mappings.items():
            if text in grade_lower:
                grade_number = num
                break

    if grade_number is None:
        return "unknown"

    # Map to grade ranges
    if 1 <= grade_number <= 6:
        return "1-6"
    elif 7 <= grade_number <= 8:
        return "7-8"
    elif 9 <= grade_number <= 10:
        return "9-10"
    elif 11 <= grade_number <= 12:
        return "11-12"
    else:
        return "unknown"

def validate_grade_level_format(grade_level: str) -> bool:
    """Validate if grade level can be mapped to a known range"""
    return get_grade_range_for_level(grade_level) != "unknown"