import asyncio
import csv
import io
import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple
from decimal import Decimal
from motor.motor_asyncio import AsyncIOMotorCollection
from bson import ObjectId

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

from ..models.grade_level_fee_rate import (
    BulkPaymentImportRequest,
    BulkPaymentImportItem,
    BulkPaymentImportResult,
    get_grade_range_for_level,
    validate_grade_level_format
)

class GradeLevelBulkImportHandler:
    """Handler for grade-level aware bulk payment imports"""

    def __init__(
        self,
        students_collection: AsyncIOMotorCollection,
        payments_collection: AsyncIOMotorCollection,
        grade_rates_collection: AsyncIOMotorCollection,
        fee_categories_collection: AsyncIOMotorCollection,
        bulk_imports_collection: AsyncIOMotorCollection
    ):
        self.students_collection = students_collection
        self.payments_collection = payments_collection
        self.grade_rates_collection = grade_rates_collection
        self.fee_categories_collection = fee_categories_collection
        self.bulk_imports_collection = bulk_imports_collection

    async def process_file(
        self,
        file_content: bytes,
        filename: str,
        import_request: BulkPaymentImportRequest,
        user_id: str
    ) -> BulkPaymentImportResult:
        """Process CSV or Excel file for bulk payment import with grade-level rates"""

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
                "payment_period": import_request.payment_period,
                "fee_type": import_request.fee_type,
                "due_date": import_request.due_date,
                "validate_only": import_request.validate_only,
                "notes": import_request.notes,
                "status": "processing",
                "total_items": len(file_data),
                "successful_imports": 0,
                "failed_imports": 0,
                "validation_errors": [],
                "import_summary": {},
                "created_at": timestamp,
                "created_by": user_id
            }

            await self.bulk_imports_collection.insert_one(import_record)

            # Load grade-level fee rates for this branch
            grade_rates = await self._load_grade_rates(
                import_request.branch_id,
                import_request.academic_year
            )

            if not grade_rates:
                raise ValueError(f"No grade-level fee rates configured for branch {import_request.branch_id} in {import_request.academic_year}")

            # Process each file row
            validation_errors = []
            successful_imports = 0
            failed_imports = 0
            import_summary = {"grade_breakdown": {}, "total_amount": Decimal('0')}

            for row_index, row_data in enumerate(file_data, start=1):
                try:
                    # Process individual row
                    result = await self._process_payment_row(
                        row_data,
                        row_index,
                        import_request,
                        grade_rates,
                        user_id
                    )

                    if result["success"]:
                        successful_imports += 1
                        grade_range = result["grade_range"]
                        amount = result["amount"]

                        # Update summary
                        if grade_range not in import_summary["grade_breakdown"]:
                            import_summary["grade_breakdown"][grade_range] = {
                                "count": 0,
                                "total_amount": Decimal('0')
                            }

                        import_summary["grade_breakdown"][grade_range]["count"] += 1
                        import_summary["grade_breakdown"][grade_range]["total_amount"] += amount
                        import_summary["total_amount"] += amount
                    else:
                        failed_imports += 1
                        validation_errors.append(result["error"])

                except Exception as e:
                    failed_imports += 1
                    validation_errors.append({
                        "row": row_index,
                        "error": f"Unexpected error: {str(e)}"
                    })

            # Convert Decimal to string for MongoDB storage
            import_summary_serialized = self._serialize_summary(import_summary)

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
                        "import_summary": import_summary_serialized,
                        "processed_at": datetime.now(timezone.utc)
                    }
                }
            )

            return BulkPaymentImportResult(
                id=import_id,
                total_items=len(file_data),
                successful_imports=successful_imports,
                failed_imports=failed_imports,
                validation_errors=validation_errors,
                import_summary=import_summary_serialized,
                status=final_status,
                created_at=timestamp,
                processed_at=datetime.now(timezone.utc),
                branch_id=import_request.branch_id,
                academic_year=import_request.academic_year,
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

    async def _load_grade_rates(
        self,
        branch_id: str,
        academic_year: str
    ) -> Dict[str, Dict[str, Decimal]]:
        """Load grade-level fee rates for the specified branch and academic year"""

        cursor = self.grade_rates_collection.find({
            "branch_id": branch_id,
            "academic_year": academic_year,
            "is_active": True
        })

        rates = {}
        async for doc in cursor:
            grade_range = doc["grade_range"]
            rates[grade_range] = {
                "registration_fee": Decimal(str(doc["registration_fee"])),
                "quarterly_fee": Decimal(str(doc["quarterly_fee"]))
            }

        return rates

    async def _process_payment_row(
        self,
        row_data: Dict[str, str],
        row_index: int,
        import_request: BulkPaymentImportRequest,
        grade_rates: Dict[str, Dict[str, Decimal]],
        user_id: str
    ) -> Dict[str, Any]:
        """Process individual payment row"""

        try:
            # Extract required fields from file - support both old and new column formats
            student_id = (row_data.get('Student ID', '') or row_data.get('student_id', '')).strip()
            student_name = (row_data.get('Student Name', '') or row_data.get('student_name', '')).strip()
            grade_level = (row_data.get('Grade', '') or row_data.get('grade_level', '')).strip()

            # Check for custom amount in the new format (Registration Fee or Quarter Fee)
            registration_fee = row_data.get('Registration Fee', '').strip()
            quarter_fee = row_data.get('Quarter Fee', '').strip()
            custom_amount = row_data.get('amount', '').strip()  # Legacy format

            notes = row_data.get('notes', '').strip()

            # Validate required fields
            if not student_id:
                return {
                    "success": False,
                    "error": {"row": row_index, "error": "Missing student_id"}
                }

            if not grade_level:
                return {
                    "success": False,
                    "error": {"row": row_index, "error": "Missing grade_level"}
                }

            # Validate student exists
            student = await self.students_collection.find_one({
                "student_id": student_id,
                "branch_id": import_request.branch_id
            })

            if not student:
                return {
                    "success": False,
                    "error": {"row": row_index, "error": f"Student {student_id} not found in branch"}
                }

            # Map grade level to grade range
            grade_range = get_grade_range_for_level(grade_level)
            if grade_range == "unknown":
                return {
                    "success": False,
                    "error": {"row": row_index, "error": f"Cannot map grade level '{grade_level}' to known range"}
                }

            # Get fee amount - check new format first, then legacy format
            amount_to_use = None

            # Check for specific fee type amounts in new format
            if import_request.fee_type == "registration" and registration_fee:
                amount_to_use = registration_fee
            elif import_request.fee_type == "quarterly" and quarter_fee:
                amount_to_use = quarter_fee
            elif custom_amount:  # Legacy format
                amount_to_use = custom_amount

            if amount_to_use:
                try:
                    amount = Decimal(amount_to_use)
                except:
                    return {
                        "success": False,
                        "error": {"row": row_index, "error": f"Invalid amount: {amount_to_use}"}
                    }
            else:
                # Use grade-level rates
                if grade_range not in grade_rates:
                    return {
                        "success": False,
                        "error": {"row": row_index, "error": f"No fee rates configured for grade range {grade_range}"}
                    }

                rate_config = grade_rates[grade_range]
                if import_request.fee_type == "registration":
                    amount = rate_config["registration_fee"]
                else:  # quarterly
                    amount = rate_config["quarterly_fee"]

            # Check for duplicate payment
            existing_payment = await self.payments_collection.find_one({
                "student_id": str(student["_id"]),
                "branch_id": import_request.branch_id,
                "academic_year": import_request.academic_year,
                "payment_period": import_request.payment_period,
                "fee_type": import_request.fee_type
            })

            if existing_payment:
                return {
                    "success": False,
                    "error": {"row": row_index, "error": f"Payment already exists for student {student_id} in period {import_request.payment_period}"}
                }

            # Create payment record (if not validate_only)
            if not import_request.validate_only:
                # Generate receipt number
                receipt_number = await self._generate_receipt_number(import_request.branch_id)

                # Set payment date for completed payments
                payment_date = datetime.now(timezone.utc)

                # Get or create fee category for the fee type
                fee_category_id = await self._get_or_create_fee_category(
                    import_request.fee_type,
                    import_request.branch_id,
                    amount
                )
                print(f"💳 DEBUG: Fee category ID retrieved: {fee_category_id}")

                payment_doc = {
                    "student_id": str(student["_id"]),
                    "branch_id": import_request.branch_id,
                    "academic_year": import_request.academic_year,
                    "payment_period": import_request.payment_period,
                    "fee_type": import_request.fee_type,
                    "fee_category_id": fee_category_id,  # ✅ Fix: Map fee type to category
                    "amount": str(amount),
                    "due_date": import_request.due_date,
                    "status": "completed",  # ✅ Fix: Set status to completed for bulk imports
                    "payment_method": "cash",  # ✅ Fix: Default to cash for bulk imports
                    "payment_date": payment_date,  # ✅ Fix: Set payment date for dashboard stats
                    "receipt_number": receipt_number,  # ✅ Fix: Generate receipt number
                    "verification_status": "verified",  # Bulk imports are pre-verified
                    "notes": notes or None,
                    "created_at": datetime.now(timezone.utc),
                    "created_by": user_id,
                    "import_id": import_request.branch_id,  # Link to import operation
                }
                print(f"📄 DEBUG: Payment document being created: {payment_doc}")

                # Insert payment
                result = await self.payments_collection.insert_one(payment_doc)
                payment_id = str(result.inserted_id)

                # ✅ Fix: Generate receipt after payment creation
                await self._generate_payment_receipt(
                    payment_id,
                    payment_doc,
                    student,
                    import_request.branch_id
                )

            return {
                "success": True,
                "grade_range": grade_range,
                "amount": amount
            }

        except Exception as e:
            return {
                "success": False,
                "error": {"row": row_index, "error": f"Processing error: {str(e)}"}
            }

    def _serialize_summary(self, summary: Dict[str, Any]) -> Dict[str, Any]:
        """Convert Decimal values to strings for MongoDB storage"""
        serialized = {}
        for key, value in summary.items():
            if key == "grade_breakdown":
                serialized[key] = {}
                for grade_range, breakdown in value.items():
                    serialized[key][grade_range] = {
                        "count": breakdown["count"],
                        "total_amount": str(breakdown["total_amount"])
                    }
            elif isinstance(value, Decimal):
                serialized[key] = str(value)
            else:
                serialized[key] = value
        return serialized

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

    async def _generate_receipt_number(self, branch_id: str) -> str:
        """Generate a unique receipt number for the payment"""
        # Get the latest receipt number for this branch
        last_payment = await self.payments_collection.find_one(
            {"branch_id": branch_id, "receipt_number": {"$ne": None}},
            sort=[("created_at", -1)]
        )

        if last_payment and last_payment.get("receipt_number"):
            try:
                # Extract number from receipt like RCP-BRANCH-00123
                parts = last_payment["receipt_number"].split("-")
                if len(parts) >= 3:
                    last_num = int(parts[-1])
                    next_num = last_num + 1
                else:
                    next_num = 1
            except (ValueError, IndexError):
                next_num = 1
        else:
            next_num = 1

        # Generate receipt number with branch prefix
        branch_code = branch_id[:8].upper()  # Use first 8 chars of branch ID
        return f"RCP-{branch_code}-{next_num:05d}"

    async def _get_or_create_fee_category(self, fee_type: str, branch_id: str, amount: Decimal) -> str:
        """Get existing fee category or create one for the fee type"""
        print(f"🔍 DEBUG: _get_or_create_fee_category called with fee_type='{fee_type}', branch_id='{branch_id}', amount={amount}")

        # Map fee types to category names
        category_name_map = {
            "registration": "Registration Fee",
            "quarterly": "Quarterly Fee",
            "tuition": "Tuition Fee",
            "exam": "Exam Fee",
            "library": "Library Fee",
            "transport": "Transport Fee",
            "uniform": "Uniform Fee",
            "other": "Other Fee"
        }

        category_name = category_name_map.get(fee_type, f"{fee_type.title()} Fee")
        print(f"🏷️ DEBUG: Mapped fee_type '{fee_type}' to category_name '{category_name}'")

        # Check if category already exists
        existing_category = await self.fee_categories_collection.find_one({
            "name": category_name,
            "branch_id": branch_id
        })
        print(f"📂 DEBUG: Existing category search result: {existing_category}")

        if existing_category:
            category_id = str(existing_category["_id"])
            print(f"✅ DEBUG: Found existing fee category with ID: {category_id}")
            return category_id

        # Create new fee category
        category_doc = {
            "name": category_name,
            "description": f"Auto-created from bulk import ({fee_type} fee)",
            "amount": str(amount),
            "branch_id": branch_id,
            "is_mandatory": True,
            "is_active": True,
            "due_period": "quarterly" if fee_type == "quarterly" else "annual",
            "created_at": datetime.now(timezone.utc),
            "created_by": "bulk_import_system"
        }

        print(f"🆕 DEBUG: Creating new fee category: {category_doc}")
        result = await self.fee_categories_collection.insert_one(category_doc)
        new_category_id = str(result.inserted_id)
        print(f"✨ DEBUG: Created new fee category with ID: {new_category_id}")
        return new_category_id

    async def _generate_payment_receipt(self, payment_id: str, payment_doc: dict, student: dict, branch_id: str):
        """Generate a receipt for the payment"""
        try:
            from ..models.payment_receipt import PaymentReceiptCreate

            # Create receipt record
            receipt_doc = {
                "payment_id": payment_id,
                "receipt_number": payment_doc["receipt_number"],
                "student_id": payment_doc["student_id"],
                "branch_id": branch_id,
                "student_name": f"{student.get('first_name', '')} {student.get('father_name', '')} {student.get('grandfather_name', '')}".strip(),
                "amount": payment_doc["amount"],
                "payment_method": payment_doc["payment_method"],
                "payment_date": payment_doc["payment_date"],
                "fee_type": payment_doc["fee_type"],
                "academic_year": payment_doc["academic_year"],
                "payment_period": payment_doc["payment_period"],
                "status": "generated",
                "template_id": None,  # Use default template
                "generated_at": datetime.now(timezone.utc),
                "generated_by": payment_doc["created_by"]
            }

            # Insert receipt record (this would normally be in payment_receipts collection)
            # For now, we'll add receipt info directly to payment document
            await self.payments_collection.update_one(
                {"_id": ObjectId(payment_id)},
                {"$set": {
                    "receipt_generated": True,
                    "receipt_generated_at": datetime.now(timezone.utc)
                }}
            )

        except Exception as e:
            print(f"⚠️ Failed to generate receipt for payment {payment_id}: {str(e)}")
            # Don't fail the entire import if receipt generation fails