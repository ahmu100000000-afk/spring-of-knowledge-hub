# Student Bulk Import System

A comprehensive student bulk import system with robust duplicate prevention for the Spring of Knowledge Hub. This system allows efficient bulk student enrollment through CSV/Excel files while maintaining data integrity.

## 🚀 Features

- **Multi-format Support**: Import students from CSV (.csv) or Excel (.xlsx) files
- **Robust Duplicate Prevention**: Prevents duplicate students based on identity fields and student IDs
- **Branch Isolation**: Duplicate checking is performed within the same branch only
- **Comprehensive Validation**: Validates all required fields, data formats, and related entities
- **Detailed Error Reporting**: Provides specific error messages for each failed import
- **Import History**: Track and monitor all import operations
- **Validation Mode**: Validate files without creating records
- **Audit Logging**: Complete audit trail for all import operations

## 📋 Requirements

### Required Dependencies
- FastAPI
- Motor (Async MongoDB driver)
- Pydantic
- Python-multipart

### Optional Dependencies (for Excel support)
- Pandas
- OpenPyXL

Install with:
```bash
pip install fastapi motor pydantic python-multipart pandas openpyxl
```

## 🔧 Setup

### 1. Quick Setup
```bash
# Run the complete setup
python setup_student_bulk_import.py --all
```

### 2. Manual Setup

#### File Structure
Ensure the following files are created:
- `app/utils/student_bulk_import_handler.py` - Main import logic
- `app/models/student_bulk_import.py` - Pydantic models
- `app/routers/student_bulk_import.py` - API endpoints
- `create_student_indexes.py` - Database index creation

#### Router Integration
Add the student bulk import router to your main application:

```python
# In your main.py or equivalent
from app.routers import student_bulk_import

# Add with other student routes
app.include_router(students.router, prefix="/api/students", tags=["students"])
app.include_router(student_bulk_import.router, prefix="/api/students", tags=["students"])
```

#### Database Setup
```bash
# Check for existing duplicates
python create_student_indexes.py --check-only

# Create indexes (no duplicates should exist)
python create_student_indexes.py

# Or resolve duplicates automatically
python create_student_indexes.py --resolve-duplicates
```

## 📊 Database Schema

### Indexes Created
1. **Compound Unique Index**: `(first_name, father_name, grandfather_name, branch_id)`
2. **Student ID Index**: `(student_id, branch_id)`
3. **Query Optimization Indexes**: `branch_id`, `status`, `grade_level`

### Collections
- **students**: Main student collection with duplicate prevention
- **student_bulk_imports**: Import operation tracking and history

## 🔄 Duplicate Prevention Logic

The system prevents duplicates using two methods:

### 1. Identity-Based Duplicate Detection
- **Fields**: `first_name + father_name + grandfather_name + branch_id`
- **Scope**: Within the same branch only
- **Normalization**: Names are normalized (lowercase, stripped) for comparison

### 2. Student ID Duplicate Detection
- **Fields**: `student_id + branch_id`
- **Scope**: Within the same branch only
- **Validation**: Case-insensitive comparison

## 📋 CSV/Excel Structure

### Required Columns
- `First Name` - Student's first name
- `Grade Level` - Student's grade level (1-12, KG, etc.)

### Recommended Columns
- `Father Name` - Student's father name (important for duplicate prevention)
- `Grandfather Name` - Student's grandfather name (important for duplicate prevention)
- `Last Name` - Student's last name
- `Student ID` - Unique student identifier (auto-generated if empty)
- `Date of Birth` - Birth date (YYYY-MM-DD format)
- `Gender` - Male/Female/M/F
- `Phone` - Contact phone number
- `Email` - Email address
- `Address` - Student address
- `Emergency Contact Name` - Emergency contact
- `Emergency Contact Phone` - Emergency contact phone
- `Admission Date` - Admission date
- `Status` - Student status (Active, Inactive, etc.)

### Example CSV
```csv
First Name,Father Name,Grandfather Name,Last Name,Student ID,Date of Birth,Gender,Grade Level,Phone,Email,Address,Emergency Contact Name,Emergency Contact Phone,Admission Date,Status
Ahmed,Mohammed,Abdullah,Al-Rashid,,2010-05-15,Male,5,+966501234567,parent@example.com,"123 Main Street, Riyadh",Father,+966501234567,2023-09-01,Active
Fatima,Ahmed,Omar,Al-Qahtani,,2011-08-20,Female,4,+966521234567,mother@example.com,"456 King Street, Jeddah",Mother,+966521234567,2023-09-01,Active
```

## 🛠 API Endpoints

### 1. Bulk Import Students
```http
POST /api/students/bulk-import
Content-Type: multipart/form-data

file: [CSV/XLSX file]
import_request: JSON string with:
{
  "branch_id": "branch_id_here",
  "academic_year": "2024-2025",
  "validate_only": false,
  "notes": "Optional notes"
}
```

### 2. Get Import Status
```http
GET /api/students/bulk-import/{import_id}
Authorization: Bearer {token}
```

### 3. Get Import History
```http
GET /api/students/bulk-import-history?branch_id={branch_id}&limit=50&skip=0
Authorization: Bearer {token}
```

### 4. Validate CSV Structure
```http
GET /api/students/validate-csv
```

### 5. Delete Import Record (Admin Only)
```http
DELETE /api/students/bulk-import/{import_id}
Authorization: Bearer {admin_token}
```

## 🔐 Permissions

### Required Permissions
- `student.create` or `student.manage` - Create students via bulk import
- `student.read` or `student.manage` - View import history and status
- `student.create_any_branch` - Import to any branch (for HQ users)

### Branch Isolation
- Regular users can only import to their assigned branch
- HQ users with appropriate permissions can import to any branch
- Duplicate checking is always branch-scoped

## 📝 Usage Examples

### Using curl

#### Import Students
```bash
curl -X POST "http://localhost:8000/api/students/bulk-import" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "file=@students.csv" \
  -F 'import_request={"branch_id": "YOUR_BRANCH_ID", "academic_year": "2024-2025", "validate_only": false, "notes": "Fall enrollment"}'
```

#### Validate Only
```bash
curl -X POST "http://localhost:8000/api/students/bulk-import" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "file=@students.csv" \
  -F 'import_request={"branch_id": "YOUR_BRANCH_ID", "validate_only": true, "notes": "Validation only"}'
```

#### Check Status
```bash
curl -X GET "http://localhost:8000/api/students/bulk-import/{import_id}" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## 🔍 Error Handling

### Common Errors

#### Duplicate Student
```json
{
  "detail": {
    "error": "Duplicate student found",
    "type": "identity",
    "details": "Student with name 'Ahmed Mohammed Abdullah' already exists in this branch (Student ID: STU001)"
  }
}
```

#### Missing Required Fields
```json
{
  "detail": "Validation failed for row 5: Missing required field: First Name"
}
```

#### Invalid Branch
```json
{
  "detail": "Branch not found: invalid_branch_id"
}
```

## 📊 Import Result Format

```json
{
  "id": "import_uuid_here",
  "total_items": 100,
  "successful_imports": 95,
  "failed_imports": 5,
  "validation_errors": [
    {
      "row": 10,
      "error": "Duplicate student found",
      "is_duplicate": true,
      "duplicate_type": "identity"
    }
  ],
  "import_summary": {
    "grade_breakdown": {
      "1": 25,
      "2": 20,
      "3": 30
    },
    "duplicates_found": 3
  },
  "status": "completed_with_errors",
  "created_at": "2023-09-01T10:00:00Z",
  "processed_at": "2023-09-01T10:02:00Z",
  "branch_id": "branch_id_here"
}
```

## 🛠 Maintenance

### Regular Tasks

#### Check for Duplicates
```bash
python create_student_indexes.py --check-only
```

#### Recreate Indexes
```bash
python create_student_indexes.py
```

#### Monitor Import History
```bash
# Check recent imports via API
curl -X GET "http://localhost:8000/api/students/bulk-import-history?branch_id=YOUR_BRANCH_ID" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Performance Optimization

1. **Large Files**: For files with >1000 students, consider splitting into smaller batches
2. **Indexes**: Ensure all indexes are created for optimal performance
3. **Memory**: Monitor memory usage during large imports

## 🔄 Integration with Existing System

### Parent Account Creation
The system automatically creates parent accounts for imported students if the existing parent creation logic is present.

### Class Assignment
Students can be assigned to existing classes using the `Class ID` column. Validation ensures the class exists.

### Audit Logging
All import operations are logged to the audit system with:
- Import details and statistics
- User who performed the import
- Success/failure status
- Individual error details

## 🚨 Important Notes

1. **Data Integrity**: Always run validation mode first before actual imports
2. **Backup**: Backup your student data before bulk imports
3. **Testing**: Test with small datasets first
4. **Branch Scope**: Duplicate checking is branch-scoped only
5. **Permissions**: Ensure proper user permissions are set up

## 🆘 Troubleshooting

### Common Issues

#### Index Creation Fails
- **Problem**: Duplicate students exist
- **Solution**: Run `python create_student_indexes.py --resolve-duplicates`

#### Import Fails Midway
- **Problem**: Large file or server timeout
- **Solution**: Split file into smaller batches (<500 students per file)

#### Permission Denied
- **Problem**: User lacks required permissions
- **Solution**: Check user role and permissions in RBAC system

#### Branch Not Found
- **Problem**: Invalid branch ID
- **Solution**: Verify branch exists and user has access

## 📞 Support

For issues and questions:
1. Check the error messages in the import results
2. Verify file format matches the expected structure
3. Ensure all required dependencies are installed
4. Check database indexes are properly created

## 🔄 Version History

- **v1.0.0**: Initial release with CSV/Excel support and duplicate prevention
- **v1.1.0**: Added validation mode and enhanced error reporting
- **v1.2.0**: Added comprehensive audit logging and import history