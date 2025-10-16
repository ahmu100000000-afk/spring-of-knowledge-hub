import asyncio
import csv
import io
import uuid
import logging
from datetime import datetime, timezone, date
from typing import List, Dict, Any, Optional, Tuple
from motor.motor_asyncio import AsyncIOMotorCollection
from bson import ObjectId

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

from ..models.student import StudentCreate, Student
from ..models.student_bulk_import import (
    BulkStudentImportRequest,
    BulkStudentImportItem,
    BulkStudentImportResult
)
from ..services.student_account_service import student_account_service

# Configure logging
logger = logging.getLogger(__name__)

class StudentBulkImportHandler:
    """Handler for bulk student imports with duplicate prevention"""

    def __init__(
        self,
        students_collection: AsyncIOMotorCollection,
        bulk_imports_collection: AsyncIOMotorCollection,
        classes_collection: AsyncIOMotorCollection,
        branches_collection: AsyncIOMotorCollection
    ):
        self.students_collection = students_collection
        self.bulk_imports_collection = bulk_imports_collection
        self.classes_collection = classes_collection
        self.branches_collection = branches_collection

    async def process_file(
        self,
        file_content: bytes,
        filename: str,
        import_request: BulkStudentImportRequest,
        user_id: str
    ) -> BulkStudentImportResult:
        """Process CSV or Excel file for bulk student import with duplicate detection"""

        import_id = str(uuid.uuid4())
        timestamp = datetime.now(timezone.utc)

        try:
            # Parse file content based on extension
            file_data = self._parse_file_content(file_content, filename)
            if not file_data:
                raise ValueError("File is empty or invalid")

            # Create import record
            import_record = {
                "_id": import_id,
                "branch_id": import_request.branch_id,
                "academic_year": import_request.academic_year,
                "validate_only": import_request.validate_only,
                "notes": import_request.notes,
                "status": "processing",
                "total_items": len(file_data),
                "successful_imports": 0,
                "failed_imports": 0,
                "validation_errors": [],
                "import_summary": {"grade_breakdown": {}, "duplicates_found": 0},
                "created_at": timestamp,
                "created_by": user_id
            }

            await self.bulk_imports_collection.insert_one(import_record)

            # Load existing students for duplicate checking
            existing_students = await self._load_existing_students_for_branch(import_request.branch_id)

            # Process each file row
            validation_errors = []
            successful_imports = 0
            failed_imports = 0
            duplicates_found = 0
            import_summary = {"grade_breakdown": {}, "duplicates_found": 0}

            for row_index, row_data in enumerate(file_data, start=1):
                try:
                    # Process individual row
                    result = await self._process_student_row(
                        row_data,
                        row_index,
                        import_request,
                        existing_students,
                        user_id
                    )

                    if result["success"]:
                        successful_imports += 1
                        grade_level = result["grade_level"]

                        # Update summary
                        if grade_level not in import_summary["grade_breakdown"]:
                            import_summary["grade_breakdown"][grade_level] = 0
                        import_summary["grade_breakdown"][grade_level] += 1
                    else:
                        failed_imports += 1
                        if result.get("is_duplicate"):
                            duplicates_found += 1
                        validation_errors.append(result["error"])

                except Exception as e:
                    failed_imports += 1
                    validation_errors.append({
                        "row": row_index,
                        "error": f"Unexpected error: {str(e)}"
                    })

            # Update import summary
            import_summary["duplicates_found"] = duplicates_found

            # Update import record
            final_status = "completed" if failed_imports == 0 else "completed_with_errors"
            await self.bulk_imports_collection.update_one(
                {"_id": import_id},
                {
                    "$set": {
                        "status": final_status,
                        "successful_imports": successful_imports,
                        "failed_imports": failed_imports,
                        "validation_errors": validation_errors,
                        "import_summary": import_summary,
                        "processed_at": datetime.now(timezone.utc)
                    }
                }
            )

            return BulkStudentImportResult(
                id=import_id,
                total_items=len(file_data),
                successful_imports=successful_imports,
                failed_imports=failed_imports,
                validation_errors=validation_errors,
                import_summary=import_summary,
                status=final_status,
                created_at=timestamp,
                processed_at=datetime.now(timezone.utc),
                branch_id=import_request.branch_id,
                created_by=user_id
            )

        except Exception as e:
            # Update import record with error status
            await self.bulk_imports_collection.update_one(
                {"_id": import_id},
                {
                    "$set": {
                        "status": "failed",
                        "error_message": str(e),
                        "processed_at": datetime.now(timezone.utc)
                    }
                }
            )
            raise

    def _parse_file_content(self, file_content: bytes, filename: str) -> List[Dict[str, str]]:
        """Parse CSV or Excel file content into list of dictionaries"""
        try:
            file_extension = filename.lower().split('.')[-1] if '.' in filename else ''

            if file_extension == 'xlsx':
                return self._parse_excel_content(file_content)
            elif file_extension == 'csv':
                return self._parse_csv_content(file_content)
            else:
                # Try to auto-detect based on content
                try:
                    return self._parse_csv_content(file_content)
                except:
                    return self._parse_excel_content(file_content)
        except Exception as e:
            raise ValueError(f"Error parsing file: {str(e)}")

    def _parse_csv_content(self, file_content: bytes) -> List[Dict[str, str]]:
        """Parse CSV file content into list of dictionaries"""
        try:
            content_str = file_content.decode('utf-8')
            csv_reader = csv.DictReader(io.StringIO(content_str))
            return list(csv_reader)
        except Exception as e:
            raise ValueError(f"Error parsing CSV file: {str(e)}")

    def _parse_excel_content(self, file_content: bytes) -> List[Dict[str, str]]:
        """Parse Excel file content into list of dictionaries"""
        if not PANDAS_AVAILABLE:
            raise ValueError("Excel support not available. Please install pandas: pip install pandas openpyxl")

        try:
            # Read Excel file using pandas
            df = pd.read_excel(io.BytesIO(file_content), engine='openpyxl')

            # Convert to list of dictionaries, handling NaN values
            result = []
            for _, row in df.iterrows():
                row_dict = {}
                for col in df.columns:
                    value = row[col]
                    # Convert NaN/None to empty string
                    if pd.isna(value):
                        row_dict[str(col)] = ''
                    else:
                        row_dict[str(col)] = str(value).strip()
                result.append(row_dict)

            return result
        except Exception as e:
            raise ValueError(f"Error parsing Excel file: {str(e)}")

    async def _load_existing_students_for_branch(self, branch_id: str) -> Dict[str, List[Dict[str, Any]]]:
        """Load existing students for duplicate checking"""
        cursor = self.students_collection.find({
            "branch_id": branch_id
        })

        # Create a dictionary keyed by identity tuple (first_name + father_name + grandfather_name)
        existing_students = {}
        async for student in cursor:
            key = self._generate_student_identity_key(
                student.get("first_name", ""),
                student.get("father_name", ""),
                student.get("grandfather_name", "")
            )
            if key not in existing_students:
                existing_students[key] = []
            existing_students[key].append(student)

        return existing_students

    def _generate_student_identity_key(self, first_name: str, father_name: str, grandfather_name: str) -> str:
        """Generate a unique identity key for duplicate detection"""
        # Normalize names (lowercase, strip spaces)
        normalized = {
            "first_name": first_name.lower().strip() if first_name else "",
            "father_name": father_name.lower().strip() if father_name else "",
            "grandfather_name": grandfather_name.lower().strip() if grandfather_name else ""
        }
        # Create compound key
        return f"{normalized['first_name']}|{normalized['father_name']}|{normalized['grandfather_name']}"

    async def _process_student_row(
        self,
        row_data: Dict[str, str],
        row_index: int,
        import_request: BulkStudentImportRequest,
        existing_students: Dict[str, List[Dict[str, Any]]],
        user_id: str
    ) -> Dict[str, Any]:
        """Process individual student row"""

        try:
            # Extract required fields from file - support multiple column formats
            student_data = self._extract_student_data_from_row(row_data)

            # Validate required fields
            validation_error = self._validate_required_fields(student_data, row_index)
            if validation_error:
                return validation_error

            # Check for duplicates
            duplicate_check = await self._check_for_duplicates(
                student_data,
                existing_students,
                import_request.branch_id,
                row_index
            )
            if duplicate_check:
                return duplicate_check

            # Validate related entities
            entity_validation = await self._validate_related_entities(student_data, import_request.branch_id, row_index)
            if entity_validation:
                return entity_validation

            # Create student record (if not validate_only)
            if not import_request.validate_only:
                student_id = await self._create_student_record(student_data, user_id)
                return {
                    "success": True,
                    "grade_level": student_data.get("grade_level", "unknown"),
                    "student_id": student_id
                }
            else:
                # Validation only - return success
                return {
                    "success": True,
                    "grade_level": student_data.get("grade_level", "unknown"),
                    "message": "Validation passed - record would be created"
                }

        except Exception as e:
            return {
                "success": False,
                "error": {"row": row_index, "error": f"Processing error: {str(e)}"}
            }

    def _extract_student_data_from_row(self, row_data: Dict[str, str]) -> Dict[str, str]:
        """Extract student data from CSV/Excel row with flexible column mapping"""

        # Flexible column name mapping
        column_mappings = {
            "first_name": ["first_name", "First Name", "firstName", "FirstName"],
            "father_name": ["father_name", "Father Name", "fatherName", "FatherName"],
            "grandfather_name": ["grandfather_name", "Grandfather Name", "grandfatherName", "GrandfatherName"],
            "last_name": ["last_name", "Last Name", "lastName", "LastName"],
            "mother_name": ["mother_name", "Mother Name", "motherName", "MotherName"],
            "date_of_birth": ["date_of_birth", "Date of Birth", "dob", "DOB", "birth_date"],
            "gender": ["gender", "Gender", "sex", "Sex"],
            "student_id": ["student_id", "Student ID", "studentId", "StudentId", "admission_number"],
            "grade_level": ["grade_level", "Grade Level", "grade", "Grade", "class", "Class"],
            "phone": ["phone", "Phone", "telephone", "Telephone", "contact", "Contact"],
            "email": ["email", "Email", "email_address", "Email Address"],
            "address": ["address", "Address", "home_address", "Home Address"],
            "emergency_contact_name": ["emergency_contact_name", "Emergency Contact Name", "emergency_name"],
            "emergency_contact_phone": ["emergency_contact_phone", "Emergency Contact Phone", "emergency_phone"],
            "admission_date": ["admission_date", "Admission Date", "enrollment_date"],
            "status": ["status", "Status", "student_status"]
        }

        student_data = {}

        for field, possible_columns in column_mappings.items():
            value = None
            for column in possible_columns:
                value = row_data.get(column, '').strip()
                if value:
                    break
            student_data[field] = value

        # Add branch_id from import request
        student_data["branch_id"] = import_request.branch_id if hasattr(import_request, 'branch_id') else ""

        return student_data

    def _validate_required_fields(self, student_data: Dict[str, str], row_index: int) -> Optional[Dict[str, Any]]:
        """Validate required student fields"""

        # Required fields for student creation
        required_fields = ["first_name", "grade_level"]

        for field in required_fields:
            if not student_data.get(field, '').strip():
                return {
                    "success": False,
                    "error": {
                        "row": row_index,
                        "error": f"Missing required field: {field}",
                        "field": field
                    }
                }

        # Validate gender if provided
        gender = student_data.get("gender", "").strip().lower()
        if gender and gender not in ["male", "female", "m", "f"]:
            return {
                "success": False,
                "error": {
                    "row": row_index,
                    "error": f"Invalid gender: {gender}. Allowed values: Male, Female, M, F",
                    "field": "gender"
                }
            }

        # Validate date format if provided
        if student_data.get("date_of_birth"):
            try:
                # Try to parse date
                if isinstance(student_data["date_of_birth"], str):
                    # Try multiple date formats
                    date_formats = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%d"]
                    parsed_date = None
                    for fmt in date_formats:
                        try:
                            parsed_date = datetime.strptime(student_data["date_of_birth"], fmt).date()
                            break
                        except ValueError:
                            continue

                    if not parsed_date:
                        raise ValueError("Invalid date format")

                    student_data["date_of_birth"] = parsed_date
            except Exception as e:
                return {
                    "success": False,
                    "error": {
                        "row": row_index,
                        "error": f"Invalid date of birth: {student_data['date_of_birth']}. Expected format: YYYY-MM-DD",
                        "field": "date_of_birth"
                    }
                }

        return None

    async def _check_for_duplicates(
        self,
        student_data: Dict[str, str],
        existing_students: Dict[str, List[Dict[str, Any]]],
        branch_id: str,
        row_index: int
    ) -> Optional[Dict[str, Any]]:
        """Check for duplicate students based on name identity"""

        identity_key = self._generate_student_identity_key(
            student_data.get("first_name", ""),
            student_data.get("father_name", ""),
            student_data.get("grandfather_name", "")
        )

        if identity_key in existing_students:
            duplicates = existing_students[identity_key]

            # Additional check: if student_id is provided, check for exact match
            provided_student_id = student_data.get("student_id", "").strip()
            if provided_student_id:
                for dup in duplicates:
                    if dup.get("student_id", "").lower() == provided_student_id.lower():
                        return {
                            "success": False,
                            "error": {
                                "row": row_index,
                                "error": f"Duplicate student found with same Student ID: {provided_student_id}",
                                "is_duplicate": True,
                                "duplicate_type": "student_id",
                                "existing_student_id": dup.get("student_id")
                            }
                        }

            # Identity-based duplicate
            return {
                "success": False,
                "error": {
                    "row": row_index,
                    "error": f"Duplicate student found: {student_data.get('first_name')} {student_data.get('father_name')} {student_data.get('grandfather_name')}",
                    "is_duplicate": True,
                    "duplicate_type": "identity",
                    "identity_key": identity_key,
                    "existing_students": [
                        {
                            "student_id": dup.get("student_id"),
                            "name": f"{dup.get('first_name', '')} {dup.get('father_name', '')} {dup.get('grandfather_name', '')}".strip()
                        }
                        for dup in duplicates[:3]  # Limit to first 3 duplicates
                    ]
                }
            }

        return None

    async def _validate_related_entities(self, student_data: Dict[str, str], branch_id: str, row_index: int) -> Optional[Dict[str, Any]]:
        """Validate that related entities (branch, class) exist"""

        # Validate branch exists
        try:
            from bson import ObjectId
            if ObjectId.is_valid(branch_id):
                branch = await self.branches_collection.find_one({"_id": ObjectId(branch_id)})
            else:
                branch = await self.branches_collection.find_one({"_id": branch_id})

            if not branch:
                return {
                    "success": False,
                    "error": {
                        "row": row_index,
                        "error": f"Branch not found: {branch_id}",
                        "field": "branch_id"
                    }
                }
        except Exception as e:
            return {
                "success": False,
                "error": {
                    "row": row_index,
                    "error": f"Invalid branch ID: {branch_id}",
                    "field": "branch_id"
                }
            }

        # Validate class if provided
        class_id = student_data.get("class_id", "").strip()
        if class_id:
            try:
                if ObjectId.is_valid(class_id):
                    class_doc = await self.classes_collection.find_one({"_id": ObjectId(class_id)})
                else:
                    class_doc = await self.classes_collection.find_one({"_id": class_id})

                if not class_doc:
                    return {
                        "success": False,
                        "error": {
                            "row": row_index,
                            "error": f"Class not found: {class_id}",
                            "field": "class_id"
                        }
                    }
            except Exception as e:
                return {
                    "success": False,
                    "error": {
                        "row": row_index,
                        "error": f"Invalid class ID: {class_id}",
                        "field": "class_id"
                    }
                }

        return None

    async def _create_student_record(self, student_data: Dict[str, str], user_id: str) -> str:
        """Create student record in database with authentication account"""

        now = datetime.utcnow()

        # Prepare student document
        doc = {
            "student_id": student_data.get("student_id", ""),
            "first_name": student_data.get("first_name", "").strip(),
            "last_name": student_data.get("last_name", "").strip(),
            "father_name": student_data.get("father_name", "").strip(),
            "grandfather_name": student_data.get("grandfather_name", "").strip(),
            "mother_name": student_data.get("mother_name", "").strip(),
            "gender": student_data.get("gender", "").strip() or None,
            "grade_level": student_data.get("grade_level", "").strip(),
            "class_id": student_data.get("class_id", "").strip() or None,
            "phone": student_data.get("phone", "").strip() or None,
            "email": student_data.get("email", "").strip() or None,
            "address": student_data.get("address", "").strip() or None,
            "emergency_contact_name": student_data.get("emergency_contact_name", "").strip() or None,
            "emergency_contact_phone": student_data.get("emergency_contact_phone", "").strip() or None,
            "branch_id": student_data.get("branch_id", "").strip(),
            "status": student_data.get("status", "").strip() or "Active",
            "created_at": now,
            "updated_at": now,
            "created_by": user_id
        }

        # Handle date fields
        if student_data.get("date_of_birth"):
            if isinstance(student_data["date_of_birth"], date):
                doc["date_of_birth"] = datetime.combine(student_data["date_of_birth"], datetime.min.time())
            else:
                doc["date_of_birth"] = datetime.combine(date.fromisoformat(student_data["date_of_birth"]), datetime.min.time())

        if student_data.get("admission_date"):
            try:
                admission_date = date.fromisoformat(student_data["admission_date"])
                doc["admission_date"] = datetime.combine(admission_date, datetime.min.time())
            except:
                doc["admission_date"] = now
        else:
            doc["admission_date"] = now

        # Generate student_id if not provided
        if not doc["student_id"]:
            doc["student_id"] = await self._generate_student_id(doc["branch_id"])

        # Insert student record first
        result = await self.students_collection.insert_one(doc)
        student_mongodb_id = str(result.inserted_id)

        # Create student authentication account automatically
        try:
            account_result = await student_account_service.create_student_account(
                student_data=doc,
                user_id=user_id,
                force_password_change=True,
                generate_default=True
            )

            # Update student record with authentication credentials
            await self.students_collection.update_one(
                {"_id": result.inserted_id},
                {
                    "$set": {
                        "password_hash": account_result.get("password_hash"),
                        "password_changed": False,  # Force change on first login
                        "password_last_changed_at": now,
                        "account_created_at": now,
                        "account_created_by": user_id,
                        "default_password": account_result.get("default_password"),
                        "login_method": "student_id",
                        "account_locked": False,
                        "account_locked_until": None,
                        "failed_login_attempts": 0,
                        "updated_at": now
                    }
                }
            )

            logger.info(f"Bulk import: Student authentication account created for {doc.get('student_id')}: default password {account_result.get('default_password', 'N/A')}")

        except Exception as account_error:
            # Log error but don't fail the student import
            logger.error(f"Bulk import: Failed to create student authentication account for {doc.get('student_id')}: {str(account_error)}")
            # Account creation failure shouldn't prevent student record creation

        return student_mongodb_id

    async def _generate_student_id(self, branch_id: str) -> str:
        """Generate a unique student ID for the branch"""

        # Get branch code
        branch = await self.branches_collection.find_one({"_id": ObjectId(branch_id) if ObjectId.is_valid(branch_id) else branch_id})
        branch_code = branch.get("code", "BRN") if branch else "BRN"

        # Get latest student number for this branch
        latest_student = await self.students_collection.find_one(
            {"student_id": {"$regex": f"^{branch_code}-"}},
            sort=[("student_id", -1)]
        )

        if latest_student and latest_student.get("student_id"):
            try:
                # Extract number from ID like BRN-0001
                parts = latest_student["student_id"].split("-")
                if len(parts) >= 2:
                    last_num = int(parts[-1])
                    next_num = last_num + 1
                else:
                    next_num = 1
            except (ValueError, IndexError):
                next_num = 1
        else:
            next_num = 1

        # Generate ID with zero-padding
        return f"{branch_code}-{next_num:04d}"

    async def get_import_status(self, import_id: str) -> Optional[Dict[str, Any]]:
        """Get the status of a bulk import operation"""
        result = await self.bulk_imports_collection.find_one({"_id": import_id})
        if result:
            result["id"] = str(result["_id"])
            del result["_id"]
        return result

    async def get_import_history(
        self,
        branch_id: str,
        limit: int = 50,
        skip: int = 0
    ) -> List[Dict[str, Any]]:
        """Get import history for a branch"""
        cursor = self.bulk_imports_collection.find(
            {"branch_id": branch_id}
        ).sort("created_at", -1).skip(skip).limit(limit)

        imports = []
        async for doc in cursor:
            doc["id"] = str(doc["_id"])
            del doc["_id"]
            imports.append(doc)

        return imports