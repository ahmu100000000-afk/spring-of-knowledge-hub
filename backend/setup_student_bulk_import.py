#!/usr/bin/env python3
"""
Student Bulk Import Setup Script

This script helps set up the student bulk import system by:
1. Creating necessary database indexes
2. Adding the router to the main application
3. Providing usage examples and documentation

Usage:
    python setup_student_bulk_import.py [--create-indexes] [--check-setup]
"""

import asyncio
import sys
import os
from pathlib import Path

# Add the backend directory to Python path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

from create_student_indexes import check_existing_duplicates, create_student_indexes

def check_router_integration():
    """Check if the student bulk import router is properly integrated"""

    print("🔍 Checking router integration...")

    # Check main application files
    main_files = [
        "app/main.py",
        "app/main_dynamic.py",
        "app/main_branch_aware.py"
    ]

    router_added = False
    router_line = None

    for main_file in main_files:
        file_path = backend_dir / main_file
        if file_path.exists():
            print(f"📄 Checking {main_file}...")

            try:
                with open(file_path, 'r') as f:
                    content = f.read()

                # Look for student_bulk_import router inclusion
                if "student_bulk_import" in content:
                    router_added = True
                    # Find the line with router inclusion
                    lines = content.split('\n')
                    for i, line in enumerate(lines):
                        if "student_bulk_import" in line:
                            router_line = f"Line {i+1}: {line.strip()}"
                            break

                    print(f"✅ Student bulk import router found in {main_file}")
                    if router_line:
                        print(f"   {router_line}")
                    break
                else:
                    print(f"⚠️  Student bulk import router not found in {main_file}")

            except Exception as e:
                print(f"❌ Error reading {main_file}: {e}")

    if not router_added:
        print("\n❌ Student bulk import router not integrated into main application")
        print("\n📝 To integrate the router, add the following to your main application file:")
        print("""
# Add this import at the top of your main.py file:
from app.routers import student_bulk_import

# Add this line with your other router inclusions:
app.include_router(student_bulk_import.router, prefix="/api/students", tags=["students"])

# Example placement with other student routes:
app.include_router(students.router, prefix="/api/students", tags=["students"])
app.include_router(student_bulk_import.router, prefix="/api/students", tags=["students"])
        """)
        return False

    print("✅ Router integration verified")
    return True

def check_dependencies():
    """Check if all required dependencies are available"""

    print("\n🔍 Checking dependencies...")

    # Required Python packages
    required_packages = [
        "fastapi",
        "motor",
        "pydantic",
        "python-multipart"
    ]

    optional_packages = [
        "pandas",
        "openpyxl"
    ]

    missing_required = []
    missing_optional = []

    for package in required_packages:
        try:
            __import__(package)
            print(f"✅ {package}")
        except ImportError:
            missing_required.append(package)
            print(f"❌ {package} (required)")

    for package in optional_packages:
        try:
            __import__(package)
            print(f"✅ {package}")
        except ImportError:
            missing_optional.append(package)
            print(f"⚠️  {package} (optional)")

    if missing_required:
        print(f"\n❌ Missing required packages: {', '.join(missing_required)}")
        print("Install with: pip install " + " ".join(missing_required))
        return False

    if missing_optional:
        print(f"\n⚠️  Missing optional packages: {', '.join(missing_optional)}")
        print("Install with: pip install " + " ".join(missing_optional))
        print("These are needed for Excel file support in bulk imports")

    print("✅ Dependencies check completed")
    return True

def check_file_structure():
    """Check if all required files exist"""

    print("\n🔍 Checking file structure...")

    required_files = [
        "app/utils/student_bulk_import_handler.py",
        "app/models/student_bulk_import.py",
        "app/routers/student_bulk_import.py",
        "create_student_indexes.py"
    ]

    missing_files = []

    for file_path in required_files:
        full_path = backend_dir / file_path
        if full_path.exists():
            print(f"✅ {file_path}")
        else:
            missing_files.append(file_path)
            print(f"❌ {file_path}")

    if missing_files:
        print(f"\n❌ Missing files: {', '.join(missing_files)}")
        return False

    print("✅ File structure check completed")
    return True

def generate_usage_examples():
    """Generate usage examples and documentation"""

    print("\n📝 Generating usage examples...")

    examples = {
        "curl_import": """# Bulk import students using curl
curl -X POST "http://localhost:8000/api/students/bulk-import" \\
  -H "Authorization: Bearer YOUR_TOKEN" \\
  -F "file=@students.csv" \\
  -F 'import_request={"branch_id": "YOUR_BRANCH_ID", "academic_year": "2024-2025", "validate_only": false, "notes": "Fall enrollment"}'
        """,

        "curl_validate": """# Validate CSV file without importing
curl -X POST "http://localhost:8000/api/students/bulk-import" \\
  -H "Authorization: Bearer YOUR_TOKEN" \\
  -F "file=@students.csv" \\
  -F 'import_request={"branch_id": "YOUR_BRANCH_ID", "validate_only": true, "notes": "Validation only"}'
        """,

        "curl_status": """# Check import status
curl -X GET "http://localhost:8000/api/students/bulk-import/{import_id}" \\
  -H "Authorization: Bearer YOUR_TOKEN"
        """,

        "curl_history": """# Get import history
curl -X GET "http://localhost:8000/api/students/bulk-import-history?branch_id=YOUR_BRANCH_ID" \\
  -H "Authorization: Bearer YOUR_TOKEN"
        """,

        "curl_structure": """# Get expected CSV structure
curl -X GET "http://localhost:8000/api/students/validate-csv"
        """
    }

    print("\n📚 Usage Examples:")
    print("=" * 50)

    for title, example in examples.items():
        print(f"\n{title.replace('_', ' ').title()}:")
        print("-" * 30)
        print(example)

    return examples

def generate_csv_template():
    """Generate a CSV template for student imports"""

    csv_template = """First Name,Father Name,Grandfather Name,Last Name,Student ID,Date of Birth,Gender,Grade Level,Phone,Email,Address,Emergency Contact Name,Emergency Contact Phone,Admission Date,Status
Ahmed,Mohammed,Abdullah,Al-Rashid,,2010-05-15,Male,5,+966501234567,parent@example.com,"123 Main Street, Riyadh",Father,+966501234567,2023-09-01,Active
Fatima,Ahmed,Omar,Al-Qahtani,,2011-08-20,Female,4,+966521234567,mother@example.com,"456 King Street, Jeddah",Mother,+966521234567,2023-09-01,Active
"""

    template_path = backend_dir / "student_import_template.csv"

    try:
        with open(template_path, 'w') as f:
            f.write(csv_template)

        print(f"\n✅ CSV template created: {template_path}")
        print("   You can use this template as a starting point for your student imports")
        return template_path

    except Exception as e:
        print(f"\n❌ Error creating CSV template: {e}")
        return None

async def main():
    """Main setup function"""

    import argparse
    parser = argparse.ArgumentParser(description="Setup student bulk import system")
    parser.add_argument("--check-setup", action="store_true", help="Check if system is properly set up")
    parser.add_argument("--create-indexes", action="store_true", help="Create database indexes")
    parser.add_argument("--check-duplicates", action="store_true", help="Check for existing duplicates")
    parser.add_argument("--generate-examples", action="store_true", help="Generate usage examples")
    parser.add_argument("--create-template", action="store_true", help="Create CSV template")
    parser.add_argument("--all", action="store_true", help="Run all setup checks and tasks")

    args = parser.parse_args()

    print("🎯 Student Bulk Import Setup Tool")
    print("=" * 50)

    # Always run basic checks
    print("\n🔍 Running basic setup checks...")

    structure_ok = check_file_structure()
    deps_ok = check_dependencies()
    router_ok = check_router_integration()

    if not all([structure_ok, deps_ok]):
        print("\n❌ Basic setup checks failed. Please resolve the issues above.")
        return False

    if args.check_setup or args.all:
        print("\n✅ Basic setup checks passed!")

        # Check database setup
        print("\n🔍 Checking database setup...")
        no_duplicates = await check_existing_duplicates()

        if no_duplicates:
            print("✅ Database ready for unique indexes")
        else:
            print("⚠️  Database has existing duplicates")
            print("   Run 'python create_student_indexes.py --resolve-duplicates' to fix them")

    if args.check_duplicates or args.all:
        print("\n🔍 Checking for existing duplicates...")
        await check_existing_duplicates()

    if args.create_indexes or args.all:
        print("\n🚀 Creating database indexes...")
        await create_student_indexes()

    if args.generate_examples or args.all:
        generate_usage_examples()

    if args.create_template or args.all:
        generate_csv_template()

    if not any([args.check_setup, args.create_indexes, args.check_duplicates,
                args.generate_examples, args.create_template, args.all]):
        print("\n📖 Available commands:")
        print("  --check-setup     Run complete setup verification")
        print("  --create-indexes  Create database indexes")
        print("  --check-duplicates Check for existing duplicates")
        print("  --generate-examples Show usage examples")
        print("  --create-template  Create CSV template")
        print("  --all             Run all setup tasks")
        print("\nExample: python setup_student_bulk_import.py --all")

    print("\n✨ Setup completed!")
    return True

if __name__ == "__main__":
    asyncio.run(main())