"""
Database Constraint Tests for Student Duplicate Prevention
Tests the unique indexes and database-level duplicate prevention
"""

import pytest
import asyncio
import json
from datetime import datetime, timezone
from typing import Dict, List, Any
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import DuplicateKeyError
from bson import ObjectId
import os
from dotenv import load_dotenv

load_dotenv()

# Database configuration
MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "test_spring_of_knowledge")

class TestStudentDatabaseConstraints:
    """Test database constraints for student duplicate prevention"""

    @pytest.fixture(scope="class")
    async def db_client(self):
        """Setup database client for testing"""
        client = AsyncIOMotorClient(MONGO_URI)
        db = client[DATABASE_NAME]

        # Ensure clean state
        await db.students.delete_many({})
        await db.student_bulk_imports.delete_many({})

        yield db

        # Cleanup
        await db.students.delete_many({})
        await db.student_bulk_imports.delete_many({})
        client.close()

    @pytest.fixture
    async def students_collection(self, db_client):
        """Get students collection"""
        return db_client.students

    @pytest.fixture
    async def branches_collection(self, db_client):
        """Get branches collection"""
        return db_client.branches

    @pytest.fixture
    async def test_branch(self, branches_collection):
        """Create test branch"""
        branch_data = {
            "name": "Test Branch",
            "code": "TEST",
            "address": "123 Test Street",
            "phone": "+966501234567",
            "email": "test@example.com",
            "status": "Active",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }

        result = await branches_collection.insert_one(branch_data)
        branch_data["_id"] = result.inserted_id
        return branch_data

    @pytest.fixture
    async def sample_student(self, test_branch):
        """Create sample student data"""
        return {
            "student_id": "TEST-0001",
            "first_name": "Ahmed",
            "father_name": "Mohammed",
            "grandfather_name": "Ali",
            "last_name": "Al-Rashid",
            "gender": "Male",
            "grade_level": "5",
            "class_id": "class-123",
            "branch_id": str(test_branch["_id"]),
            "status": "Active",
            "date_of_birth": datetime(2010, 5, 15),
            "admission_date": datetime.now(timezone.utc),
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }

    @pytest.fixture
    async def create_indexes(self, students_collection):
        """Create unique indexes for testing"""
        # Create compound unique index for identity fields
        await students_collection.create_index(
            [
                ("first_name", 1),
                ("father_name", 1),
                ("grandfather_name", 1),
                ("branch_id", 1)
            ],
            unique=True,
            name="student_identity_unique_idx",
            partialFilterExpression={
                "first_name": {"$exists": True, "$ne": ""},
                "branch_id": {"$exists": True}
            }
        )

        # Create unique index for student_id and branch_id
        await students_collection.create_index(
            [("student_id", 1), ("branch_id", 1)],
            unique=True,
            name="student_id_branch_unique_idx",
            partialFilterExpression={
                "student_id": {"$exists": True, "$ne": ""}
            }
        )

        yield

        # Cleanup indexes
        await students_collection.drop_index("student_identity_unique_idx")
        await students_collection.drop_index("student_id_branch_unique_idx")

    class TestIdentityConstraints:
        """Test identity-based duplicate prevention constraints"""

        @pytest.mark.asyncio
        async def test_unique_identity_constraint(self, students_collection, sample_student, create_indexes):
            """Test that identical student identities are prevented"""

            # Insert first student
            result1 = await students_collection.insert_one(sample_student)
            assert result1.inserted_id is not None

            # Try to insert duplicate identity (same name in same branch)
            duplicate_student = sample_student.copy()
            duplicate_student["student_id"] = "TEST-0002"
            duplicate_student["_id"] = ObjectId()

            # Should raise DuplicateKeyError
            with pytest.raises(DuplicateKeyError) as exc_info:
                await students_collection.insert_one(duplicate_student)

            # Verify error message contains index name
            error_message = str(exc_info.value)
            assert "student_identity_unique_idx" in error_message

            # Verify only one student exists
            count = await students_collection.count_documents({
                "first_name": "Ahmed",
                "father_name": "Mohammed",
                "grandfather_name": "Ali",
                "branch_id": sample_student["branch_id"]
            })
            assert count == 1

        @pytest.mark.asyncio
        async def test_different_branches_allow_same_identity(self, students_collection, sample_student, create_indexes, branches_collection):
            """Test that same student identity is allowed in different branches"""

            # Create second branch
            branch2_data = {
                "name": "Test Branch 2",
                "code": "TEST2",
                "address": "456 Test Street",
                "status": "Active",
                "created_at": datetime.now(timezone.utc)
            }
            result2 = await branches_collection.insert_one(branch2_data)
            branch2_id = str(result2.inserted_id)

            # Insert first student in first branch
            result1 = await students_collection.insert_one(sample_student)
            assert result1.inserted_id is not None

            # Insert student with same identity in different branch
            student2 = sample_student.copy()
            student2["student_id"] = "TEST-0002"
            student2["branch_id"] = branch2_id
            student2["_id"] = ObjectId()

            # Should succeed - different branch
            result2 = await students_collection.insert_one(student2)
            assert result2.inserted_id is not None

            # Verify both students exist
            count = await students_collection.count_documents({
                "first_name": "Ahmed",
                "father_name": "Mohammed",
                "grandfather_name": "Ali"
            })
            assert count == 2

        @pytest.mark.asyncio
        async def test_case_sensitive_identity_constraint(self, students_collection, sample_student, create_indexes):
            """Test case sensitivity in identity constraints"""

            # Insert first student
            result1 = await students_collection.insert_one(sample_student)
            assert result1.inserted_id is not None

            # Try to insert with different case
            case_variant = sample_student.copy()
            case_variant["student_id"] = "TEST-0002"
            case_variant["first_name"] = "ahmed"  # lowercase
            case_variant["father_name"] = "mohammed"  # lowercase
            case_variant["grandfather_name"] = "ali"  # lowercase
            case_variant["_id"] = ObjectId()

            # Should succeed - case is different
            result2 = await students_collection.insert_one(case_variant)
            assert result2.inserted_id is not None

            # Verify both exist
            count = await students_collection.count_documents({
                "branch_id": sample_student["branch_id"]
            })
            assert count == 2

        @pytest.mark.asyncio
        async def test_partial_name_fields_constraint(self, students_collection, sample_student, create_indexes):
            """Test constraint behavior with partial name fields"""

            # Insert student with all name fields
            result1 = await students_collection.insert_one(sample_student)
            assert result1.inserted_id is not None

            # Try to insert with missing grandfather name
            partial_student = sample_student.copy()
            partial_student["student_id"] = "TEST-0002"
            partial_student["grandfather_name"] = ""
            partial_student["_id"] = ObjectId()

            # Should succeed - missing grandfather name makes it different
            result2 = await students_collection.insert_one(partial_student)
            assert result2.inserted_id is not None

            # Try to insert with missing first name (should not trigger constraint due to partial filter)
            no_first_name = sample_student.copy()
            no_first_name["student_id"] = "TEST-0003"
            no_first_name["first_name"] = ""
            no_first_name["_id"] = ObjectId()

            # Should succeed - partial filter excludes empty first_name
            result3 = await students_collection.insert_one(no_first_name)
            assert result3.inserted_id is not None

    class TestStudentIDConstraints:
        """Test student ID duplicate prevention constraints"""

        @pytest.mark.asyncio
        async def test_unique_student_id_constraint(self, students_collection, sample_student, create_indexes):
            """Test that duplicate student IDs are prevented in same branch"""

            # Insert first student
            result1 = await students_collection.insert_one(sample_student)
            assert result1.inserted_id is not None

            # Try to insert duplicate student ID in same branch
            duplicate_student = sample_student.copy()
            duplicate_student["first_name"] = "Different"  # Different name
            duplicate_student["father_name"] = "Name"
            duplicate_student["grandfather_name"] = "Here"
            duplicate_student["_id"] = ObjectId()

            # Should raise DuplicateKeyError
            with pytest.raises(DuplicateKeyError) as exc_info:
                await students_collection.insert_one(duplicate_student)

            # Verify error message contains index name
            error_message = str(exc_info.value)
            assert "student_id_branch_unique_idx" in error_message

            # Verify only one student with that ID exists
            count = await students_collection.count_documents({
                "student_id": "TEST-0001",
                "branch_id": sample_student["branch_id"]
            })
            assert count == 1

        @pytest.mark.asyncio
        async def test_same_student_id_different_branches(self, students_collection, sample_student, create_indexes, branches_collection):
            """Test that same student ID is allowed in different branches"""

            # Create second branch
            branch2_data = {
                "name": "Test Branch 2",
                "code": "TEST2",
                "address": "456 Test Street",
                "status": "Active",
                "created_at": datetime.now(timezone.utc)
            }
            result2 = await branches_collection.insert_one(branch2_data)
            branch2_id = str(result2.inserted_id)

            # Insert first student
            result1 = await students_collection.insert_one(sample_student)
            assert result1.inserted_id is not None

            # Insert student with same ID in different branch
            student2 = sample_student.copy()
            student2["first_name"] = "Different"
            student2["branch_id"] = branch2_id
            student2["_id"] = ObjectId()

            # Should succeed - different branch
            result2 = await students_collection.insert_one(student2)
            assert result2.inserted_id is not None

            # Verify both students exist with same ID
            count = await students_collection.count_documents({
                "student_id": "TEST-0001"
            })
            assert count == 2

        @pytest.mark.asyncio
        async def test_empty_student_id_constraint(self, students_collection, sample_student, create_indexes):
            """Test constraint behavior with empty student IDs"""

            # Insert student with empty ID
            no_id_student = sample_student.copy()
            no_id_student["student_id"] = ""
            no_id_student["_id"] = ObjectId()

            result1 = await students_collection.insert_one(no_id_student)
            assert result1.inserted_id is not None

            # Insert another student with empty ID
            no_id_student2 = sample_student.copy()
            no_id_student2["student_id"] = ""
            no_id_student2["first_name"] = "Different"
            no_id_student2["_id"] = ObjectId()

            # Should succeed - partial filter excludes empty student_id
            result2 = await students_collection.insert_one(no_id_student2)
            assert result2.inserted_id is not None

    class TestPerformanceWithConstraints:
        """Test performance impact of constraints"""

        @pytest.mark.asyncio
        async def test_insert_performance_with_constraints(self, students_collection, sample_student, create_indexes):
            """Test that constraints don't significantly impact insert performance"""

            import time

            # Test insert performance
            start_time = time.time()

            students = []
            for i in range(100):
                student = sample_student.copy()
                student["student_id"] = f"TEST-{i:04d}"
                student["first_name"] = f"Student{i}"
                student["_id"] = ObjectId()
                students.append(student)

            # Insert all students
            result = await students_collection.insert_many(students)
            assert len(result.inserted_ids) == 100

            end_time = time.time()
            duration = end_time - start_time

            # Should complete within reasonable time (adjust threshold as needed)
            assert duration < 5.0, f"Insert took too long: {duration} seconds"

        @pytest.mark.asyncio
        async def test_query_performance_with_constraints(self, students_collection, sample_student, create_indexes):
            """Test that constraints don't impact query performance"""

            import time

            # Insert test data
            students = []
            for i in range(50):
                student = sample_student.copy()
                student["student_id"] = f"TEST-{i:04d}"
                student["first_name"] = f"Student{i}"
                student["father_name"] = f"Father{i}"
                student["_id"] = ObjectId()
                students.append(student)

            await students_collection.insert_many(students)

            # Test query performance
            start_time = time.time()

            # Query by identity fields
            cursor = students_collection.find({
                "first_name": "Student10",
                "father_name": "Father10",
                "grandfather_name": "Ali",
                "branch_id": sample_student["branch_id"]
            })

            results = await cursor.to_list(None)
            end_time = time.time()
            duration = end_time - start_time

            assert len(results) == 1
            assert duration < 1.0, f"Query took too long: {duration} seconds"

    class TestBulkOperationsWithConstraints:
        """Test bulk operations with constraints"""

        @pytest.mark.asyncio
        async def test_bulk_insert_with_duplicates(self, students_collection, sample_student, create_indexes):
            """Test bulk insert operations with duplicate detection"""

            # Create data with duplicates
            students = []
            for i in range(10):
                student = sample_student.copy()
                student["student_id"] = f"TEST-{i:04d}"
                student["first_name"] = f"Student{i}"
                student["_id"] = ObjectId()
                students.append(student)

            # Add duplicate
            duplicate = sample_student.copy()
            duplicate["student_id"] = "TEST-0005"  # Same as one of the above
            duplicate["first_name"] = "Student5"
            duplicate["_id"] = ObjectId()
            students.append(duplicate)

            # Should fail due to duplicate student_id
            with pytest.raises(DuplicateKeyError):
                await students_collection.insert_many(students)

            # Verify no students were inserted (transactional behavior)
            count = await students_collection.count_documents({
                "branch_id": sample_student["branch_id"]
            })
            assert count == 0

        @pytest.mark.asyncio
        async def test_ordered_bulk_insert_with_constraints(self, students_collection, sample_student, create_indexes):
            """Test ordered bulk insert with constraint violations"""

            # Create mixed data - some valid, some duplicates
            students = []

            # Valid student
            student1 = sample_student.copy()
            student1["student_id"] = "VALID-001"
            student1["first_name"] = "Valid1"
            student1["_id"] = ObjectId()
            students.append(student1)

            # Duplicate student ID
            duplicate = sample_student.copy()
            duplicate["student_id"] = "VALID-001"  # Same as above
            duplicate["first_name"] = "Duplicate"
            duplicate["_id"] = ObjectId()
            students.append(duplicate)

            # Another valid student
            student2 = sample_student.copy()
            student2["student_id"] = "VALID-002"
            student2["first_name"] = "Valid2"
            student2["_id"] = ObjectId()
            students.append(student2)

            # Ordered insert should stop at first error
            with pytest.raises(DuplicateKeyError):
                await students_collection.insert_many(students, ordered=True)

            # Verify only first student was inserted
            count = await students_collection.count_documents({
                "branch_id": sample_student["branch_id"]
            })
            assert count == 1

    class TestIndexManagement:
        """Test index creation and management"""

        @pytest.mark.asyncio
        async def test_index_creation(self, students_collection):
            """Test index creation for duplicate prevention"""

            # Create identity index
            result1 = await students_collection.create_index(
                [
                    ("first_name", 1),
                    ("father_name", 1),
                    ("grandfather_name", 1),
                    ("branch_id", 1)
                ],
                unique=True,
                name="test_identity_idx",
                partialFilterExpression={
                    "first_name": {"$exists": True, "$ne": ""},
                    "branch_id": {"$exists": True}
                }
            )
            assert result1 == "test_identity_idx"

            # Create student ID index
            result2 = await students_collection.create_index(
                [("student_id", 1), ("branch_id", 1)],
                unique=True,
                name="test_student_id_idx",
                partialFilterExpression={
                    "student_id": {"$exists": True, "$ne": ""}
                }
            )
            assert result2 == "test_student_id_idx"

            # List indexes
            indexes = await students_collection.list_indexes()
            index_names = [idx["name"] for idx in indexes]

            assert "test_identity_idx" in index_names
            assert "test_student_id_idx" in index_names

            # Cleanup
            await students_collection.drop_index("test_identity_idx")
            await students_collection.drop_index("test_student_id_idx")

        @pytest.mark.asyncio
        async def test_index_uniqueness_enforcement(self, students_collection, sample_student):
            """Test that indexes actually enforce uniqueness"""

            # Create indexes
            await students_collection.create_index(
                [
                    ("first_name", 1),
                    ("father_name", 1),
                    ("grandfather_name", 1),
                    ("branch_id", 1)
                ],
                unique=True,
                name="enforcement_test_idx",
                partialFilterExpression={
                    "first_name": {"$exists": True, "$ne": ""},
                    "branch_id": {"$exists": True}
                }
            )

            # Insert first student
            await students_collection.insert_one(sample_student)

            # Try to insert duplicate
            duplicate = sample_student.copy()
            duplicate["student_id"] = "DIFF-001"
            duplicate["_id"] = ObjectId()

            # Should fail
            with pytest.raises(DuplicateKeyError):
                await students_collection.insert_one(duplicate)

            # Cleanup
            await students_collection.drop_index("enforcement_test_idx")

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])