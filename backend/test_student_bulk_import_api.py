"""
API Integration Tests for Student Bulk Import System
Tests the bulk import endpoints, duplicate prevention, and error handling
"""

import pytest
import asyncio
import json
import io
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from fastapi import status
from motor.motor_asyncio import AsyncIOMotorClient

from app.main import app
from app.models.student_bulk_import import BulkStudentImportRequest, BulkStudentImportResult
from app.utils.student_bulk_import_handler import StudentBulkImportHandler
from app.utils.dynamic_rbac import get_current_user_permissions

# Test client setup
client = TestClient(app)

# Mock data fixtures
@pytest.fixture
def mock_user_admin():
    """Mock admin user with all permissions"""
    return {
        "user_id": "admin-123",
        "role": "superadmin",
        "permissions": [
            "student.create", "student.read", "student.update", "student.delete",
            "student.create_any_branch", "student.view_all_branches", "student.manage"
        ],
        "branch_id": None  # Admin can access all branches
    }

@pytest.fixture
def mock_user_branch():
    """Mock branch user with limited permissions"""
    return {
        "user_id": "user-456",
        "role": "branch_admin",
        "permissions": ["student.create", "student.read", "student.manage"],
        "branch_id": "branch-123"
    }

@pytest.fixture
def mock_branch():
    """Mock branch data"""
    return {
        "_id": "branch-123",
        "name": "Test Branch",
        "code": "TEST",
        "created_at": datetime.now(timezone.utc)
    }

@pytest.fixture
def mock_student_data():
    """Mock student data for testing"""
    return [
        {
            "First Name": "Ahmed",
            "Father Name": "Mohammed",
            "Grandfather Name": "Ali",
            "Last Name": "Al-Rashid",
            "Gender": "Male",
            "Grade Level": "5",
            "Date of Birth": "2010-05-15",
            "Phone": "+966501234567",
            "Email": "parent@example.com",
            "Address": "123 Main Street, Riyadh"
        },
        {
            "First Name": "Fatima",
            "Father Name": "Abdullah",
            "Grandfather Name": "Hassan",
            "Last Name": "Al-Mansour",
            "Gender": "Female",
            "Grade Level": "4",
            "Date of Birth": "2011-08-22",
            "Phone": "+966551234567",
            "Email": "parent2@example.com",
            "Address": "456 King Street, Riyadh"
        }
    ]

@pytest.fixture
def mock_duplicate_student_data():
    """Mock student data with duplicates"""
    return [
        {
            "First Name": "Ahmed",
            "Father Name": "Mohammed",
            "Grandfather Name": "Ali",
            "Gender": "Male",
            "Grade Level": "5"
        },
        {
            "First Name": "Ahmed",
            "Father Name": "Mohammed",
            "Grandfather Name": "Ali",  # Duplicate of first student
            "Gender": "Male",
            "Grade Level": "5"
        },
        {
            "First Name": "Fatima",
            "Father Name": "Abdullah",
            "Grandfather Name": "Hassan",
            "Gender": "Female",
            "Grade Level": "4"
        }
    ]

@pytest.fixture
def mock_invalid_student_data():
    """Mock invalid student data"""
    return [
        {
            "First Name": "",  # Missing required field
            "Father Name": "Mohammed",
            "Grandfather Name": "Ali",
            "Gender": "Male",
            "Grade Level": "5"
        },
        {
            "First Name": "Ahmed",
            "Father Name": "Mohammed",
            "Grandfather Name": "Ali",
            "Gender": "Invalid",  # Invalid gender
            "Grade Level": "5"
        },
        {
            "First Name": "Fatima",
            "Father Name": "Abdullah",
            "Grandfather Name": "Hassan",
            "Gender": "Female",
            "Grade Level": "4",
            "Date of Birth": "invalid-date"  # Invalid date
        }
    ]

@pytest.fixture
def sample_csv_content(mock_student_data):
    """Generate CSV content from mock student data"""
    headers = ["First Name", "Father Name", "Grandfather Name", "Last Name", "Gender", "Grade Level", "Date of Birth", "Phone", "Email", "Address"]
    rows = []
    for student in mock_student_data:
        rows.append([
            student["First Name"],
            student["Father Name"],
            student["Grandfather Name"],
            student["Last Name"],
            student["Gender"],
            student["Grade Level"],
            student["Date of Birth"],
            student["Phone"],
            student["Email"],
            student["Address"]
        ])

    csv_content = ",".join(headers) + "\n"
    for row in rows:
        csv_content += ",".join(row) + "\n"

    return csv_content

@pytest.fixture
def sample_csv_file(sample_csv_content):
    """Create a sample CSV file for testing"""
    return ("students.csv", io.BytesIO(sample_csv_content.encode('utf-8')), "text/csv")

class TestBulkImportAPI:
    """Test cases for bulk import API endpoints"""

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    @patch('app.routers.student_bulk_import.StudentBulkImportHandler')
    def test_bulk_import_success_admin(self, mock_handler_class, mock_get_user, mock_user_admin, mock_branch, sample_csv_file):
        """Test successful bulk import by admin user"""
        # Setup mocks
        mock_get_user.return_value = mock_user_admin

        mock_handler = AsyncMock()
        mock_handler_class.return_value = mock_handler

        mock_result = BulkStudentImportResult(
            id="import-123",
            total_items=2,
            successful_imports=2,
            failed_imports=0,
            validation_errors=[],
            import_summary={"grade_breakdown": {"5": 1, "4": 1}, "duplicates_found": 0},
            status="completed",
            created_at=datetime.now(timezone.utc),
            processed_at=datetime.now(timezone.utc),
            branch_id="branch-123",
            created_by="admin-123"
        )
        mock_handler.process_file.return_value = mock_result

        # Mock database calls
        with patch('app.routers.student_bulk_import.get_branches_collection') as mock_branches_col:
            mock_branches_col.return_value.find_one.return_value = mock_branch

            # Test API call
            filename, content, content_type = sample_csv_file
            import_request = {
                "branch_id": "branch-123",
                "academic_year": "2023-2024",
                "validate_only": False,
                "notes": "Test import"
            }

            response = client.post(
                "/api/students/bulk-import",
                files={"file": (filename, content, content_type)},
                data={"import_request": json.dumps(import_request)}
            )

        # Assertions
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["id"] == "import-123"
        assert data["total_items"] == 2
        assert data["successful_imports"] == 2
        assert data["failed_imports"] == 0
        assert data["status"] == "completed"
        assert data["branch_id"] == "branch-123"

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    def test_bulk_import_unauthorized(self, mock_get_user):
        """Test bulk import by unauthorized user"""
        # Mock user without student.create permission
        mock_user = {
            "user_id": "user-789",
            "role": "teacher",
            "permissions": ["student.read"],  # No create permission
            "branch_id": "branch-123"
        }
        mock_get_user.return_value = mock_user

        # Test API call
        filename, content, content_type = ("test.csv", io.BytesIO(b"test,data"), "text/csv")
        import_request = {
            "branch_id": "branch-123",
            "validate_only": False
        }

        response = client.post(
            "/api/students/bulk-import",
            files={"file": (filename, content, content_type)},
            data={"import_request": json.dumps(import_request)}
        )

        # Assertions
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "Permission 'student.create' or 'student.manage' required" in response.json()["detail"]

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    def test_bulk_import_invalid_file_type(self, mock_get_user, mock_user_admin):
        """Test bulk import with invalid file type"""
        mock_get_user.return_value = mock_user_admin

        # Test with invalid file type
        filename, content, content_type = ("test.txt", io.BytesIO(b"test,data"), "text/plain")
        import_request = {
            "branch_id": "branch-123",
            "validate_only": False
        }

        response = client.post(
            "/api/students/bulk-import",
            files={"file": (filename, content, content_type)},
            data={"import_request": json.dumps(import_request)}
        )

        # Assertions
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Only CSV and Excel (.xlsx) files are supported" in response.json()["detail"]

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    def test_bulk_import_invalid_request_format(self, mock_get_user, mock_user_admin, sample_csv_file):
        """Test bulk import with invalid request format"""
        mock_get_user.return_value = mock_user_admin

        # Test with invalid JSON in import_request
        filename, content, content_type = sample_csv_file

        response = client.post(
            "/api/students/bulk-import",
            files={"file": (filename, content, content_type)},
            data={"import_request": "invalid-json"}
        )

        # Assertions
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Invalid import request format" in response.json()["detail"]

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    def test_bulk_import_branch_not_found(self, mock_get_user, mock_user_admin, sample_csv_file):
        """Test bulk import with non-existent branch"""
        mock_get_user.return_value = mock_user_admin

        # Mock branch collection to return None
        with patch('app.routers.student_bulk_import.get_branches_collection') as mock_branches_col:
            mock_branches_col.return_value.find_one.return_value = None

            filename, content, content_type = sample_csv_file
            import_request = {
                "branch_id": "non-existent-branch",
                "validate_only": False
            }

            response = client.post(
                "/api/students/bulk-import",
                files={"file": (filename, content, content_type)},
                data={"import_request": json.dumps(import_request)}
            )

        # Assertions
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Branch not found" in response.json()["detail"]

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    def test_bulk_import_branch_access_denied(self, mock_get_user, mock_user_branch, sample_csv_file, mock_branch):
        """Test bulk import by user trying to access different branch"""
        mock_user_branch["branch_id"] = "different-branch"  # User belongs to different branch
        mock_get_user.return_value = mock_user_branch

        with patch('app.routers.student_bulk_import.get_branches_collection') as mock_branches_col:
            mock_branches_col.return_value.find_one.return_value = mock_branch

            filename, content, content_type = sample_csv_file
            import_request = {
                "branch_id": "branch-123",  # Trying to import to different branch
                "validate_only": False
            }

            response = client.post(
                "/api/students/bulk-import",
                files={"file": (filename, content, content_type)},
                data={"import_request": json.dumps(import_request)}
            )

        # Assertions
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "You can only import students to your assigned branch" in response.json()["detail"]

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    @patch('app.routers.student_bulk_import.StudentBulkImportHandler')
    def test_bulk_import_with_duplicates(self, mock_handler_class, mock_get_user, mock_user_admin, mock_branch):
        """Test bulk import with duplicate students"""
        mock_get_user.return_value = mock_user_admin

        mock_handler = AsyncMock()
        mock_handler_class.return_value = mock_handler

        # Mock result with duplicates
        mock_result = BulkStudentImportResult(
            id="import-456",
            total_items=3,
            successful_imports=2,
            failed_imports=1,
            validation_errors=[
                {
                    "row": 2,
                    "error": "Duplicate student found: Ahmed Mohammed Ali",
                    "is_duplicate": True,
                    "duplicate_type": "identity",
                    "identity_key": "ahmed|mohammed|ali"
                }
            ],
            import_summary={"grade_breakdown": {"5": 2, "4": 1}, "duplicates_found": 1},
            status="completed_with_errors",
            created_at=datetime.now(timezone.utc),
            processed_at=datetime.now(timezone.utc),
            branch_id="branch-123",
            created_by="admin-123"
        )
        mock_handler.process_file.return_value = mock_result

        with patch('app.routers.student_bulk_import.get_branches_collection') as mock_branches_col:
            mock_branches_col.return_value.find_one.return_value = mock_branch

            # Create CSV with duplicates
            duplicate_csv = "First Name,Father Name,Grandfather Name,Gender,Grade Level\n"
            duplicate_csv += "Ahmed,Mohammed,Ali,Male,5\n"
            duplicate_csv += "Ahmed,Mohammed,Ali,Male,5\n"  # Duplicate
            duplicate_csv += "Fatima,Abdullah,Hassan,Female,4\n"

            filename, content, content_type = ("duplicates.csv", io.BytesIO(duplicate_csv.encode('utf-8')), "text/csv")
            import_request = {
                "branch_id": "branch-123",
                "validate_only": False
            }

            response = client.post(
                "/api/students/bulk-import",
                files={"file": (filename, content, content_type)},
                data={"import_request": json.dumps(import_request)}
            )

        # Assertions
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["total_items"] == 3
        assert data["successful_imports"] == 2
        assert data["failed_imports"] == 1
        assert data["status"] == "completed_with_errors"
        assert data["import_summary"]["duplicates_found"] == 1
        assert len(data["validation_errors"]) == 1
        assert "Duplicate student found" in data["validation_errors"][0]["error"]

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    @patch('app.routers.student_bulk_import.StudentBulkImportHandler')
    def test_validate_only_mode(self, mock_handler_class, mock_get_user, mock_user_admin, mock_branch):
        """Test bulk import in validation-only mode"""
        mock_get_user.return_value = mock_user_admin

        mock_handler = AsyncMock()
        mock_handler_class.return_value = mock_handler

        # Mock validation result
        mock_result = BulkStudentImportResult(
            id="import-validation",
            total_items=2,
            successful_imports=2,
            failed_imports=0,
            validation_errors=[],
            import_summary={"grade_breakdown": {"5": 1, "4": 1}, "duplicates_found": 0},
            status="validation_completed",
            created_at=datetime.now(timezone.utc),
            processed_at=datetime.now(timezone.utc),
            branch_id="branch-123",
            created_by="admin-123"
        )
        mock_handler.process_file.return_value = mock_result

        with patch('app.routers.student_bulk_import.get_branches_collection') as mock_branches_col:
            mock_branches_col.return_value.find_one.return_value = mock_branch

            filename, content, content_type = ("test.csv", io.BytesIO(b"test,data"), "text/csv")
            import_request = {
                "branch_id": "branch-123",
                "validate_only": True,  # Validation only mode
                "notes": "Validation test"
            }

            response = client.post(
                "/api/students/bulk-import",
                files={"file": (filename, content, content_type)},
                data={"import_request": json.dumps(import_request)}
            )

        # Assertions
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["status"] == "validation_completed"
        assert data["successful_imports"] == 2  # All passed validation
        assert data["failed_imports"] == 0

class TestImportStatusAPI:
    """Test cases for import status endpoint"""

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    @patch('app.routers.student_bulk_import.StudentBulkImportHandler')
    def test_get_import_status_success(self, mock_handler_class, mock_get_user, mock_user_admin):
        """Test successful import status retrieval"""
        mock_get_user.return_value = mock_user_admin

        mock_handler = AsyncMock()
        mock_handler_class.return_value = mock_handler

        mock_status = {
            "id": "import-123",
            "total_items": 10,
            "successful_imports": 8,
            "failed_imports": 2,
            "status": "completed",
            "branch_id": "branch-123",
            "created_by": "admin-123",
            "created_at": "2023-10-15T10:30:00Z",
            "processed_at": "2023-10-15T10:35:00Z"
        }
        mock_handler.get_import_status.return_value = mock_status

        response = client.get("/api/students/bulk-import/import-123")

        # Assertions
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == "import-123"
        assert data["status"] == "completed"

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    def test_get_import_status_not_found(self, mock_get_user, mock_user_admin):
        """Test import status for non-existent import"""
        mock_get_user.return_value = mock_user_admin

        mock_handler = AsyncMock()
        with patch('app.routers.student_bulk_import.StudentBulkImportHandler') as mock_handler_class:
            mock_handler_class.return_value = mock_handler
            mock_handler.get_import_status.return_value = None

            response = client.get("/api/students/bulk-import/non-existent")

            # Assertions
            assert response.status_code == status.HTTP_404_NOT_FOUND
            assert "Import not found" in response.json()["detail"]

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    def test_get_import_status_branch_access_denied(self, mock_get_user, mock_user_branch):
        """Test import status access denied for different branch"""
        mock_user_branch["branch_id"] = "user-branch"
        mock_get_user.return_value = mock_user_branch

        mock_handler = AsyncMock()
        with patch('app.routers.student_bulk_import.StudentBulkImportHandler') as mock_handler_class:
            mock_handler_class.return_value = mock_handler
            mock_handler.get_import_status.return_value = {
                "id": "import-123",
                "branch_id": "different-branch"  # Different from user's branch
            }

            response = client.get("/api/students/bulk-import/import-123")

            # Assertions
            assert response.status_code == status.HTTP_403_FORBIDDEN
            assert "You can only view imports for your branch" in response.json()["detail"]

class TestImportHistoryAPI:
    """Test cases for import history endpoint"""

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    @patch('app.routers.student_bulk_import.StudentBulkImportHandler')
    def test_get_import_history_admin(self, mock_handler_class, mock_get_user, mock_user_admin):
        """Test import history retrieval by admin"""
        mock_get_user.return_value = mock_user_admin

        mock_handler = AsyncMock()
        mock_handler_class.return_value = mock_handler

        mock_history = [
            {
                "id": "import-1",
                "total_items": 10,
                "successful_imports": 10,
                "failed_imports": 0,
                "status": "completed",
                "branch_id": "branch-1",
                "created_at": "2023-10-15T10:30:00Z"
            },
            {
                "id": "import-2",
                "total_items": 5,
                "successful_imports": 4,
                "failed_imports": 1,
                "status": "completed_with_errors",
                "branch_id": "branch-2",
                "created_at": "2023-10-14T15:20:00Z"
            }
        ]
        mock_handler.get_import_history.return_value = mock_history

        response = client.get("/api/students/bulk-import-history")

        # Assertions
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) == 2
        assert data[0]["id"] == "import-1"
        assert data[1]["id"] == "import-2"

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    @patch('app.routers.student_bulk_import.StudentBulkImportHandler')
    def test_get_import_history_branch_user(self, mock_handler_class, mock_get_user, mock_user_branch):
        """Test import history retrieval by branch user"""
        mock_get_user.return_value = mock_user_branch

        mock_handler = AsyncMock()
        mock_handler_class.return_value = mock_handler

        mock_history = [
            {
                "id": "import-3",
                "total_items": 8,
                "successful_imports": 7,
                "failed_imports": 1,
                "status": "completed_with_errors",
                "branch_id": "branch-123",
                "created_at": "2023-10-13T09:15:00Z"
            }
        ]
        mock_handler.get_import_history.return_value = mock_history

        response = client.get("/api/students/bulk-import-history")

        # Assertions
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) == 1
        assert data[0]["branch_id"] == "branch-123"

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    def test_get_import_history_unauthorized(self, mock_get_user):
        """Test import history by unauthorized user"""
        mock_user = {
            "user_id": "user-789",
            "role": "teacher",
            "permissions": [],  # No student permissions
            "branch_id": "branch-123"
        }
        mock_get_user.return_value = mock_user

        response = client.get("/api/students/bulk-import-history")

        # Assertions
        assert response.status_code == status.HTTP_403_FORBIDDEN

class TestCSVValidationAPI:
    """Test cases for CSV validation endpoint"""

    def test_get_csv_validation_structure(self):
        """Test CSV validation structure endpoint"""
        response = client.get("/api/students/validate-csv")

        # Assertions
        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Check required structure
        assert "required_columns" in data
        assert "recommended_columns" in data
        assert "optional_columns" in data
        assert "duplicate_prevention" in data
        assert "example_row" in data
        assert "supported_grade_levels" in data
        assert "supported_genders" in data
        assert "validation_rules" in data

        # Check specific fields
        assert "First Name" in data["required_columns"]
        assert "Grade Level" in data["required_columns"]
        assert "Father Name" in data["recommended_columns"]
        assert "Grandfather Name" in data["recommended_columns"]

        # Check duplicate prevention info
        assert data["duplicate_prevention"]["identity_fields"] == ["First Name", "Father Name", "Grandfather Name"]
        assert data["duplicate_prevention"]["scope"] == "Duplicate checking is performed within the same branch only"

class TestDeleteImportAPI:
    """Test cases for delete import record endpoint"""

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    def test_delete_import_success_admin(self, mock_get_user, mock_user_admin):
        """Test successful import record deletion by admin"""
        mock_get_user.return_value = mock_user_admin

        mock_import_record = {
            "_id": "import-123",
            "branch_id": "branch-123",
            "status": "completed",
            "total_items": 10,
            "successful_imports": 10,
            "failed_imports": 0
        }

        with patch('app.routers.student_bulk_import.get_bulk_imports_collection') as mock_collection:
            mock_collection.return_value.find_one.return_value = mock_import_record
            mock_collection.return_value.delete_one.return_value.deleted_count = 1

            response = client.delete("/api/students/bulk-import/import-123")

            # Assertions
            assert response.status_code == status.HTTP_200_OK
            assert response.json()["message"] == "Import record deleted successfully"

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    def test_delete_import_unauthorized(self, mock_get_user, mock_user_branch):
        """Test import record deletion by unauthorized user"""
        mock_get_user.return_value = mock_user_branch  # Not admin

        response = client.delete("/api/students/bulk-import/import-123")

        # Assertions
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "Admin permission required to delete import records" in response.json()["detail"]

    @patch('app.routers.student_bulk_import.get_current_user_permissions')
    def test_delete_import_not_found(self, mock_get_user, mock_user_admin):
        """Test deletion of non-existent import record"""
        mock_get_user.return_value = mock_user_admin

        with patch('app.routers.student_bulk_import.get_bulk_imports_collection') as mock_collection:
            mock_collection.return_value.find_one.return_value = None

            response = client.delete("/api/students/bulk-import/non-existent")

            # Assertions
            assert response.status_code == status.HTTP_404_NOT_FOUND
            assert "Import record not found" in response.json()["detail"]

if __name__ == "__main__":
    pytest.main([__file__, "-v"])