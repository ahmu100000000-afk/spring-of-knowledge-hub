"""
Performance Tests for Student Bulk Import System
Tests performance with large datasets, concurrent imports, and system stress testing
"""

import pytest
import asyncio
import time
import json
import io
import psutil
import threading
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict, Any, Optional
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
import os
from dotenv import load_dotenv

from app.utils.student_bulk_import_handler import StudentBulkImportHandler
from app.models.student_bulk_import import BulkStudentImportRequest

load_dotenv()

# Database configuration
MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "test_spring_of_knowledge")

class TestStudentBulkImportPerformance:
    """Performance tests for student bulk import system"""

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
    async def collections(self, db_client):
        """Get database collections"""
        return {
            'students': db_client.students,
            'bulk_imports': db_client.student_bulk_imports,
            'classes': db_client.classes,
            'branches': db_client.branches
        }

    @pytest.fixture
    async def test_branch(self, collections):
        """Create test branch"""
        branch_data = {
            "name": "Performance Test Branch",
            "code": "PERF",
            "address": "123 Test Street",
            "status": "Active",
            "created_at": datetime.now(timezone.utc)
        }

        result = await collections['branches'].insert_one(branch_data)
        branch_data["_id"] = result.inserted_id
        return str(result.inserted_id)

    @pytest.fixture
    async def test_class(self, collections, test_branch):
        """Create test class"""
        class_data = {
            "class_name": "Performance Test Class",
            "grade_level_id": "grade-5",
            "branch_id": test_branch,
            "max_capacity": 1000,
            "current_enrollment": 0,
            "academic_year": "2023-2024",
            "status": "Active",
            "created_at": datetime.now(timezone.utc)
        }

        result = await collections['classes'].insert_one(class_data)
        return str(result.inserted_id)

    def generate_student_data(self, count: int, branch_id: str) -> List[Dict[str, str]]:
        """Generate large dataset of student records"""
        students = []

        first_names = ["Ahmed", "Mohammed", "Omar", "Ali", "Hassan", "Ibrahim", "Abdullah", "Khalid", "Saad", "Yusuf",
                      "Fatima", "Aisha", "Maryam", "Khadija", "Zainab", "Amina", "Hana", "Sara", "Nora", "Laila"]
        father_names = ["Mohammed", "Abdullah", "Ali", "Hassan", "Ibrahim", "Omar", "Khalid", "Saad", "Yusuf", "Ahmed"]
        grandfather_names = ["Ali", "Hassan", "Ibrahim", "Abdullah", "Mohammed", "Omar", "Khalid", "Saad", "Yusuf", "Ahmed"]
        last_names = ["Al-Rashid", "Al-Mansour", "Al-Saud", "Al-Fahad", "Al-Shareef", "Al-Marwan", "Al-Majed", "Al-Osman"]

        for i in range(count):
            first_name = first_names[i % len(first_names)]
            father_name = father_names[i % len(father_names)]
            grandfather_name = grandfather_names[i % len(grandfather_names)]
            last_name = last_names[i % len(last_names)]

            # Add variation to avoid too many duplicates
            if i % 10 == 0:
                first_name += f"{i//10}"

            students.append({
                "First Name": first_name,
                "Father Name": father_name,
                "Grandfather Name": grandfather_name,
                "Last Name": last_name,
                "Gender": "Male" if i % 2 == 0 else "Female",
                "Grade Level": str((i % 12) + 1),
                "Date of Birth": f"{2010 - (i % 10)}-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}",
                "Student ID": f"PERF-{i:06d}",
                "Phone": f"+96650{1000000 + i}",
                "Email": f"parent{i}@example.com",
                "Address": f"{100 + i} Test Street, Riyadh",
                "Emergency Contact Name": f"Parent {i}",
                "Emergency Contact Phone": f"+96651{1000000 + i}",
                "Admission Date": "2023-09-01",
                "Status": "Active"
            })

        return students

    def generate_csv_content(self, students: List[Dict[str, str]]) -> str:
        """Generate CSV content from student data"""
        if not students:
            return ""

        headers = list(students[0].keys())
        csv_lines = [",".join(headers)]

        for student in students:
            values = []
            for header in headers:
                value = str(student.get(header, "")).replace(",", ";").replace("\n", " ")
                values.append(f'"{value}"' if "," in value else value)
            csv_lines.append(",".join(values))

        return "\n".join(csv_lines)

    def generate_excel_json_data(self, students: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """Generate Excel-compatible JSON data"""
        return students

    class TestLargeDatasetPerformance:
        """Test performance with large datasets"""

        @pytest.mark.asyncio
        @pytest.mark.parametrize("student_count", [100, 500, 1000, 2000])
        async def test_large_dataset_import_performance(self, collections, test_branch, test_class, student_count):
            """Test import performance with varying dataset sizes"""

            # Setup handler
            handler = StudentBulkImportHandler(
                students_collection=collections['students'],
                bulk_imports_collection=collections['bulk_imports'],
                classes_collection=collections['classes'],
                branches_collection=collections['branches']
            )

            # Generate test data
            students = self.generate_student_data(student_count, test_branch)
            csv_content = self.generate_csv_content(students)
            file_content = csv_content.encode('utf-8')

            # Create import request
            import_request = BulkStudentImportRequest(
                branch_id=test_branch,
                academic_year="2023-2024",
                validate_only=False,
                notes=f"Performance test with {student_count} students"
            )

            # Measure performance
            start_time = time.time()
            start_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB

            # Process import
            result = await handler.process_file(
                file_content=file_content,
                filename=f"performance_test_{student_count}.csv",
                import_request=import_request,
                user_id="performance-test-user"
            )

            end_time = time.time()
            end_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB

            # Performance metrics
            duration = end_time - start_time
            memory_increase = end_memory - start_memory
            throughput = student_count / duration  # students per second

            # Assertions
            assert result.total_items == student_count
            assert result.successful_imports > 0
            assert duration < 60.0, f"Import took too long: {duration:.2f}s for {student_count} students"
            assert throughput > 5, f"Throughput too low: {throughput:.2f} students/second"
            assert memory_increase < 500, f"Memory usage increased too much: {memory_increase:.2f}MB"

            # Log performance metrics
            print(f"\nPerformance Test Results:")
            print(f"  Student count: {student_count}")
            print(f"  Duration: {duration:.2f}s")
            print(f"  Throughput: {throughput:.2f} students/second")
            print(f"  Memory increase: {memory_increase:.2f}MB")
            print(f"  Success rate: {result.successful_imports}/{result.total_items} ({result.successful_imports/result.total_items*100:.1f}%)")

        @pytest.mark.asyncio
        async def test_duplicate_checking_performance(self, collections, test_branch, test_class):
            """Test performance of duplicate checking with existing data"""

            # Setup handler
            handler = StudentBulkImportHandler(
                students_collection=collections['students'],
                bulk_imports_collection=collections['bulk_imports'],
                classes_collection=collections['classes'],
                branches_collection=collections['branches']
            )

            # Create existing students to test duplicate checking
            existing_students = self.generate_student_data(1000, test_branch)

            # Insert existing students
            for i, student in enumerate(existing_students):
                student_doc = {
                    "student_id": student["Student ID"],
                    "first_name": student["First Name"],
                    "father_name": student["Father Name"],
                    "grandfather_name": student["Grandfather Name"],
                    "last_name": student["Last Name"],
                    "gender": student["Gender"],
                    "grade_level": student["Grade Level"],
                    "branch_id": test_branch,
                    "status": "Active",
                    "created_at": datetime.now(timezone.utc)
                }
                await collections['students'].insert_one(student_doc)

            # Create new data with some duplicates
            new_students = self.generate_student_data(1000, test_branch)

            # Intentionally create duplicates for first 100 students
            for i in range(100):
                new_students[i]["First Name"] = existing_students[i]["First Name"]
                new_students[i]["Father Name"] = existing_students[i]["Father Name"]
                new_students[i]["Grandfather Name"] = existing_students[i]["Grandfather Name"]

            csv_content = self.generate_csv_content(new_students)
            file_content = csv_content.encode('utf-8')

            import_request = BulkStudentImportRequest(
                branch_id=test_branch,
                academic_year="2023-2024",
                validate_only=False,
                notes="Performance test with duplicate checking"
            )

            # Measure performance
            start_time = time.time()

            result = await handler.process_file(
                file_content=file_content,
                filename="duplicate_performance_test.csv",
                import_request=import_request,
                user_id="performance-test-user"
            )

            end_time = time.time()
            duration = end_time - start_time

            # Assertions
            assert result.total_items == 1000
            assert result.failed_imports >= 100  # At least 100 duplicates should be detected
            assert duration < 30.0, f"Duplicate checking took too long: {duration:.2f}s"

            print(f"\nDuplicate Checking Performance:")
            print(f"  Existing students: 1000")
            print(f"  New students: 1000")
            print(f"  Duplicates detected: {result.failed_imports}")
            print(f"  Duration: {duration:.2f}s")
            print(f"  Throughput: {1000/duration:.2f} students/second")

        @pytest.mark.asyncio
        async def test_memory_usage_scaling(self, collections, test_branch, test_class):
            """Test memory usage scales linearly with dataset size"""

            handler = StudentBulkImportHandler(
                students_collection=collections['students'],
                bulk_imports_collection=collections['bulk_imports'],
                classes_collection=collections['classes'],
                branches_collection=collections['branches']
            )

            memory_measurements = []

            # Test with different dataset sizes
            for count in [100, 500, 1000, 2000]:
                students = self.generate_student_data(count, test_branch)
                csv_content = self.generate_csv_content(students)
                file_content = csv_content.encode('utf-8')

                import_request = BulkStudentImportRequest(
                    branch_id=test_branch,
                    academic_year="2023-2024",
                    validate_only=False,
                    notes=f"Memory test with {count} students"
                )

                # Measure memory before
                initial_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB

                # Process import
                await handler.process_file(
                    file_content=file_content,
                    filename=f"memory_test_{count}.csv",
                    import_request=import_request,
                    user_id="memory-test-user"
                )

                # Measure memory after
                final_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB
                memory_increase = final_memory - initial_memory

                memory_measurements.append((count, memory_increase))

                # Cleanup
                await collections['students'].delete_many({"branch_id": test_branch})

            # Analyze memory scaling
            print(f"\nMemory Usage Scaling:")
            for count, memory in memory_measurements:
                print(f"  {count} students: {memory:.2f}MB increase")

            # Check that memory usage is reasonable (should scale roughly linearly)
            assert len(memory_measurements) >= 3

            # Calculate memory efficiency (MB per 1000 students)
            efficiencies = [memory / (count / 1000) for count, memory in memory_measurements]
            avg_efficiency = sum(efficiencies) / len(efficiencies)

            assert avg_efficiency < 100, f"Memory efficiency too poor: {avg_efficiency:.2f}MB per 1000 students"

    class TestConcurrentImports:
        """Test concurrent import operations"""

        @pytest.mark.asyncio
        async def test_concurrent_import_performance(self, collections, test_branch, test_class):
            """Test performance with multiple concurrent imports"""

            # Create multiple branches for concurrent testing
            branch_ids = [test_branch]

            for i in range(3):
                branch_data = {
                    "name": f"Concurrent Test Branch {i+1}",
                    "code": f"CONC{i+1}",
                    "address": f"{i+1} Test Street",
                    "status": "Active",
                    "created_at": datetime.now(timezone.utc)
                }
                result = await collections['branches'].insert_one(branch_data)
                branch_ids.append(str(result.inserted_id))

            async def import_for_branch(branch_id: str, import_id: int) -> Dict[str, Any]:
                """Perform import for a specific branch"""

                handler = StudentBulkImportHandler(
                    students_collection=collections['students'],
                    bulk_imports_collection=collections['bulk_imports'],
                    classes_collection=collections['classes'],
                    branches_collection=collections['branches']
                )

                students = self.generate_student_data(200, branch_id)
                csv_content = self.generate_csv_content(students)
                file_content = csv_content.encode('utf-8')

                import_request = BulkStudentImportRequest(
                    branch_id=branch_id,
                    academic_year="2023-2024",
                    validate_only=False,
                    notes=f"Concurrent import {import_id}"
                )

                start_time = time.time()

                result = await handler.process_file(
                    file_content=file_content,
                    filename=f"concurrent_import_{import_id}.csv",
                    import_request=import_request,
                    user_id=f"concurrent-user-{import_id}"
                )

                end_time = time.time()
                duration = end_time - start_time

                return {
                    "branch_id": branch_id,
                    "import_id": import_id,
                    "duration": duration,
                    "total_items": result.total_items,
                    "successful_imports": result.successful_imports,
                    "failed_imports": result.failed_imports
                }

            # Run concurrent imports
            start_time = time.time()

            tasks = [
                import_for_branch(branch_id, i)
                for i, branch_id in enumerate(branch_ids)
            ]

            results = await asyncio.gather(*tasks)

            end_time = time.time()
            total_duration = end_time - start_time

            # Analyze results
            total_students = sum(r["total_items"] for r in results)
            total_successful = sum(r["successful_imports"] for r in results)
            max_duration = max(r["duration"] for r in results)

            # Assertions
            assert len(results) == 4
            assert total_students == 800  # 4 branches * 200 students each
            assert total_successful > 700  # Most should succeed
            assert total_duration < 60.0  # Total time should be reasonable
            assert max_duration < 30.0  # Individual imports should complete quickly

            # Calculate concurrency efficiency
            sequential_time_estimate = sum(r["duration"] for r in results)
            concurrency_efficiency = sequential_time_estimate / total_duration

            print(f"\nConcurrent Import Performance:")
            print(f"  Branches: 4")
            print(f"  Students per branch: 200")
            print(f"  Total students: {total_students}")
            print(f"  Total successful: {total_successful}")
            print(f"  Total duration: {total_duration:.2f}s")
            print(f"  Max individual duration: {max_duration:.2f}s")
            print(f"  Concurrency efficiency: {concurrency_efficiency:.2f}x")

            # Should get good concurrency benefit
            assert concurrency_efficiency > 2.0, f"Concurrency efficiency too low: {concurrency_efficiency:.2f}x"

        @pytest.mark.asyncio
        async def test_concurrent_same_branch_prevention(self, collections, test_branch, test_class):
            """Test that concurrent imports to same branch are handled correctly"""

            handler = StudentBulkImportHandler(
                students_collection=collections['students'],
                bulk_imports_collection=collections['bulk_imports'],
                classes_collection=collections['classes'],
                branches_collection=collections['branches']
            )

            # Create same student data for both imports (should create duplicates)
            students = self.generate_student_data(50, test_branch)
            csv_content = self.generate_csv_content(students)
            file_content = csv_content.encode('utf-8')

            import_request = BulkStudentImportRequest(
                branch_id=test_branch,
                academic_year="2023-2024",
                validate_only=False,
                notes="Concurrent same branch test 1"
            )

            import_request2 = BulkStudentImportRequest(
                branch_id=test_branch,
                academic_year="2023-2024",
                validate_only=False,
                notes="Concurrent same branch test 2"
            )

            # Run both imports concurrently
            start_time = time.time()

            task1 = asyncio.create_task(
                handler.process_file(
                    file_content=file_content,
                    filename="concurrent_same_branch_1.csv",
                    import_request=import_request,
                    user_id="concurrent-user-1"
                )
            )

            task2 = asyncio.create_task(
                handler.process_file(
                    file_content=file_content,
                    filename="concurrent_same_branch_2.csv",
                    import_request=import_request2,
                    user_id="concurrent-user-2"
                )
            )

            result1, result2 = await asyncio.gather(task1, task2, return_exceptions=True)

            end_time = time.time()

            # Both should complete (one will succeed, one will have duplicates)
            assert not isinstance(result1, Exception)
            assert not isinstance(result2, Exception)

            total_successful = result1.successful_imports + result2.successful_imports
            total_duplicates = (result1.import_summary.get("duplicates_found", 0) +
                              result2.import_summary.get("duplicates_found", 0))

            # Should have detected duplicates in second import
            assert total_successful >= 50  # At least one import should succeed fully
            assert total_duplicates > 0  # Should detect duplicates

            print(f"\nConcurrent Same Branch Test:")
            print(f"  Import 1: {result1.successful_imports} successful, {result1.failed_imports} failed")
            print(f"  Import 2: {result2.successful_imports} successful, {result2.failed_imports} failed")
            print(f"  Total successful: {total_successful}")
            print(f"  Total duplicates detected: {total_duplicates}")
            print(f"  Duration: {end_time - start_time:.2f}s")

    class TestStressTesting:
        """Stress tests for the import system"""

        @pytest.mark.asyncio
        async def test_maximum_file_size_handling(self, collections, test_branch, test_class):
            """Test handling of very large files"""

            handler = StudentBulkImportHandler(
                students_collection=collections['students'],
                bulk_imports_collection=collections['bulk_imports'],
                classes_collection=collections['classes'],
                branches_collection=collections['branches']
            )

            # Generate very large dataset (5000 students)
            students = self.generate_student_data(5000, test_branch)
            csv_content = self.generate_csv_content(students)

            # Verify file size
            file_size_mb = len(csv_content.encode('utf-8')) / 1024 / 1024
            print(f"\nLarge file size: {file_size_mb:.2f}MB")

            assert file_size_mb > 5, "Test file should be at least 5MB"

            file_content = csv_content.encode('utf-8')

            import_request = BulkStudentImportRequest(
                branch_id=test_branch,
                academic_year="2023-2024",
                validate_only=False,
                notes="Stress test with 5000 students"
            )

            # Measure performance
            start_time = time.time()

            result = await handler.process_file(
                file_content=file_content,
                filename="stress_test_5000.csv",
                import_request=import_request,
                user_id="stress-test-user"
            )

            end_time = time.time()
            duration = end_time - start_time

            # Assertions
            assert result.total_items == 5000
            assert result.successful_imports > 4000  # Most should succeed
            assert duration < 120.0, f"Large file processing took too long: {duration:.2f}s"

            print(f"\nStress Test Results:")
            print(f"  File size: {file_size_mb:.2f}MB")
            print(f"  Students: {result.total_items}")
            print(f"  Successful: {result.successful_imports}")
            print(f"  Failed: {result.failed_imports}")
            print(f"  Duration: {duration:.2f}s")
            print(f"  Throughput: {result.total_items/duration:.2f} students/second")

        @pytest.mark.asyncio
        async def test_rapid_successive_imports(self, collections, test_branch, test_class):
            """Test rapid successive imports to the same branch"""

            handler = StudentBulkImportHandler(
                students_collection=collections['students'],
                bulk_imports_collection=collections['bulk_imports'],
                classes_collection=collections['classes'],
                branches_collection=collections['branches']
            )

            # Perform multiple small imports in quick succession
            import_times = []
            success_rates = []

            for i in range(10):
                students = self.generate_student_data(50, test_branch)
                csv_content = self.generate_csv_content(students)
                file_content = csv_content.encode('utf-8')

                import_request = BulkStudentImportRequest(
                    branch_id=test_branch,
                    academic_year="2023-2024",
                    validate_only=False,
                    notes=f"Rapid import {i+1}"
                )

                start_time = time.time()

                result = await handler.process_file(
                    file_content=file_content,
                    filename=f"rapid_import_{i+1}.csv",
                    import_request=import_request,
                    user_id=f"rapid-user-{i+1}"
                )

                end_time = time.time()
                duration = end_time - start_time

                import_times.append(duration)
                success_rates.append(result.successful_imports / result.total_items)

                # Small delay between imports
                await asyncio.sleep(0.1)

            # Analyze performance
            avg_time = sum(import_times) / len(import_times)
            max_time = max(import_times)
            min_time = min(import_times)
            avg_success_rate = sum(success_rates) / len(success_rates)

            # Assertions
            assert avg_time < 10.0, f"Average import time too high: {avg_time:.2f}s"
            assert max_time < 15.0, f"Max import time too high: {max_time:.2f}s"
            assert avg_success_rate > 0.8, f"Success rate too low: {avg_success_rate:.2f}"

            print(f"\nRapid Successive Imports Results:")
            print(f"  Number of imports: 10")
            print(f"  Students per import: 50")
            print(f"  Average time: {avg_time:.2f}s")
            print(f"  Min time: {min_time:.2f}s")
            print(f"  Max time: {max_time:.2f}s")
            print(f"  Average success rate: {avg_success_rate:.2f}")

        @pytest.mark.asyncio
        async def test_system_resource_monitoring(self, collections, test_branch, test_class):
            """Test system resource usage during imports"""

            handler = StudentBulkImportHandler(
                students_collection=collections['students'],
                bulk_imports_collection=collections['bulk_imports'],
                classes_collection=collections['classes'],
                branches_collection=collections['branches']
            )

            # Monitor system resources
            process = psutil.Process()

            initial_cpu = process.cpu_percent()
            initial_memory = process.memory_info().rss / 1024 / 1024  # MB

            # Perform large import
            students = self.generate_student_data(1000, test_branch)
            csv_content = self.generate_csv_content(students)
            file_content = csv_content.encode('utf-8')

            import_request = BulkStudentImportRequest(
                branch_id=test_branch,
                academic_year="2023-2024",
                validate_only=False,
                notes="Resource monitoring test"
            )

            start_time = time.time()

            result = await handler.process_file(
                file_content=file_content,
                filename="resource_monitor_test.csv",
                import_request=import_request,
                user_id="resource-test-user"
            )

            end_time = time.time()

            # Measure resource usage after import
            final_cpu = process.cpu_percent()
            final_memory = process.memory_info().rss / 1024 / 1024  # MB

            cpu_usage = final_cpu - initial_cpu
            memory_usage = final_memory - initial_memory
            duration = end_time - start_time

            # Assertions
            assert result.total_items == 1000
            assert result.successful_imports > 900
            assert duration < 30.0
            assert memory_usage < 200, f"Memory usage too high: {memory_usage:.2f}MB"

            print(f"\nSystem Resource Usage:")
            print(f"  Students processed: {result.total_items}")
            print(f"  Duration: {duration:.2f}s")
            print(f"  CPU usage change: {cpu_usage:.1f}%")
            print(f"  Memory usage change: {memory_usage:.2f}MB")
            print(f"  Throughput: {result.total_items/duration:.2f} students/second")

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])