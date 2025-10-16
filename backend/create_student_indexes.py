#!/usr/bin/env python3
"""
Database index creation script for student duplicate prevention.

This script creates the necessary indexes on the students collection
to support efficient duplicate detection and data integrity.

Indexes created:
1. Compound unique index on (first_name, father_name, grandfather_name, branch_id)
2. Unique index on (student_id, branch_id)
3. Index on branch_id for efficient branch-based queries
"""

import asyncio
import sys
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
import os

load_dotenv()

# Database configuration
MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "spring_of_knowledge")

async def create_student_indexes():
    """Create indexes for student duplicate prevention"""

    print("🚀 Starting student index creation...")

    try:
        # Connect to MongoDB
        client = AsyncIOMotorClient(MONGO_URI)
        db = client[DATABASE_NAME]
        students_collection = db["students"]

        print(f"📊 Connected to database: {DATABASE_NAME}")

        # Index 1: Compound unique index for identity-based duplicate prevention
        print("🔧 Creating compound unique index for identity fields...")
        try:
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
                    "branch_id": {"$exists": true}
                }
            )
            print("✅ Compound identity unique index created successfully")
        except Exception as e:
            if "duplicate key" in str(e).lower():
                print("⚠️  Warning: Duplicate students exist. Identity index not created due to existing duplicates.")
                print("   Please resolve duplicates before enforcing this constraint.")
            else:
                print(f"❌ Error creating identity index: {e}")

        # Index 2: Unique index on student_id and branch_id
        print("🔧 Creating unique index on student_id and branch_id...")
        try:
            await students_collection.create_index(
                [("student_id", 1), ("branch_id", 1)],
                unique=True,
                name="student_id_branch_unique_idx",
                partialFilterExpression={
                    "student_id": {"$exists": true, "$ne": ""}
                }
            )
            print("✅ Student ID branch unique index created successfully")
        except Exception as e:
            if "duplicate key" in str(e).lower():
                print("⚠️  Warning: Duplicate student IDs exist. Student ID index not created due to existing duplicates.")
                print("   Please resolve duplicates before enforcing this constraint.")
            else:
                print(f"❌ Error creating student ID index: {e}")

        # Index 3: Index on branch_id for efficient queries
        print("🔧 Creating index on branch_id for efficient queries...")
        try:
            await students_collection.create_index(
                [("branch_id", 1)],
                name="branch_id_idx"
            )
            print("✅ Branch ID index created successfully")
        except Exception as e:
            print(f"❌ Error creating branch_id index: {e}")

        # Index 4: Index on status for efficient filtering
        print("🔧 Creating index on status...")
        try:
            await students_collection.create_index(
                [("status", 1)],
                name="status_idx"
            )
            print("✅ Status index created successfully")
        except Exception as e:
            print(f"❌ Error creating status index: {e}")

        # Index 5: Index on grade_level for efficient filtering
        print("🔧 Creating index on grade_level...")
        try:
            await students_collection.create_index(
                [("grade_level", 1)],
                name="grade_level_idx"
            )
            print("✅ Grade level index created successfully")
        except Exception as e:
            print(f"❌ Error creating grade_level index: {e}")

        # Index 6: Compound index for student lookups
        print("🔧 Creating compound index for student lookups...")
        try:
            await students_collection.create_index(
                [("branch_id", 1), ("grade_level", 1), ("status", 1)],
                name="branch_grade_status_idx"
            )
            print("✅ Branch-grade-status compound index created successfully")
        except Exception as e:
            print(f"❌ Error creating compound index: {e}")

        # List all indexes on the students collection
        print("\n📋 Current indexes on students collection:")
        indexes = await students_collection.list_indexes()
        for index in indexes:
            print(f"  - {index['name']}: {index['key']}")

        print("\n✨ Student index creation completed successfully!")

    except Exception as e:
        print(f"❌ Error during index creation: {e}")
        sys.exit(1)

    finally:
        # Close connection
        if 'client' in locals():
            client.close()
            print("🔒 Database connection closed")

async def check_existing_duplicates():
    """Check for existing duplicates that would prevent index creation"""

    print("\n🔍 Checking for existing duplicates...")

    try:
        # Connect to MongoDB
        client = AsyncIOMotorClient(MONGO_URI)
        db = client[DATABASE_NAME]
        students_collection = db["students"]

        # Check for duplicate student IDs within branches
        print("🔍 Checking for duplicate student IDs within branches...")
        pipeline = [
            {"$match": {"student_id": {"$ne": "", "$exists": true}}},
            {"$group": {
                "_id": {"student_id": "$student_id", "branch_id": "$branch_id"},
                "count": {"$sum": 1},
                "students": {"$push": {"_id": "$_id", "student_id": "$student_id", "first_name": "$first_name"}}
            }},
            {"$match": {"count": {"$gt": 1}}}
        ]

        student_id_duplicates = await students_collection.aggregate(pipeline).to_list(None)

        if student_id_duplicates:
            print(f"⚠️  Found {len(student_id_duplicates)} duplicate student ID groups:")
            for dup in student_id_duplicates[:5]:  # Show first 5
                print(f"   - Student ID '{dup['_id']['student_id']}' in branch '{dup['_id']['branch_id']}': {dup['count']} records")
            if len(student_id_duplicates) > 5:
                print(f"   ... and {len(student_id_duplicates) - 5} more")
        else:
            print("✅ No duplicate student IDs found")

        # Check for identity-based duplicates
        print("🔍 Checking for identity-based duplicates...")
        pipeline = [
            {"$match": {
                "first_name": {"$ne": "", "$exists": true},
                "branch_id": {"$exists": true}
            }},
            {"$group": {
                "_id": {
                    "first_name": {"$toLower": "$first_name"},
                    "father_name": {"$toLower": {"$ifNull": ["$father_name", ""]}},
                    "grandfather_name": {"$toLower": {"$ifNull": ["$grandfather_name", ""]}},
                    "branch_id": "$branch_id"
                },
                "count": {"$sum": 1},
                "students": {"$push": {
                    "_id": "$_id",
                    "student_id": "$student_id",
                    "first_name": "$first_name",
                    "father_name": "$father_name",
                    "grandfather_name": "$grandfather_name"
                }}
            }},
            {"$match": {"count": {"$gt": 1}}}
        ]

        identity_duplicates = await students_collection.aggregate(pipeline).to_list(None)

        if identity_duplicates:
            print(f"⚠️  Found {len(identity_duplicates)} identity-based duplicate groups:")
            for dup in identity_duplicates[:5]:  # Show first 5
                name = f"{dup['_id']['first_name']} {dup['_id']['father_name']} {dup['_id']['grandfather_name']}".strip()
                print(f"   - '{name}' in branch '{dup['_id']['branch_id']}': {dup['count']} records")
            if len(identity_duplicates) > 5:
                print(f"   ... and {len(identity_duplicates) - 5} more")
        else:
            print("✅ No identity-based duplicates found")

        # Summary
        total_duplicates = len(student_id_duplicates) + len(identity_duplicates)
        if total_duplicates > 0:
            print(f"\n⚠️  Total duplicate groups found: {total_duplicates}")
            print("   These duplicates must be resolved before unique indexes can be created.")
            print("   You can:")
            print("   1. Run this script with --resolve-duplicates to fix them automatically")
            print("   2. Manually resolve duplicates in your database")
            print("   3. Create non-unique indexes first to handle duplicates gracefully")
        else:
            print("\n✅ No duplicates found - ready for unique index creation!")

        return total_duplicates == 0

    except Exception as e:
        print(f"❌ Error checking duplicates: {e}")
        return False

    finally:
        # Close connection
        if 'client' in locals():
            client.close()

async def resolve_duplicates():
    """Resolve duplicates by updating them (keeping the oldest record)"""

    print("\n🔧 Resolving duplicates...")

    try:
        # Connect to MongoDB
        client = AsyncIOMotorClient(MONGO_URI)
        db = client[DATABASE_NAME]
        students_collection = db["students"]

        resolved_count = 0

        # Resolve student ID duplicates
        print("🔧 Resolving student ID duplicates...")
        pipeline = [
            {"$match": {"student_id": {"$ne": "", "$exists": true}}},
            {"$group": {
                "_id": {"student_id": "$student_id", "branch_id": "$branch_id"},
                "count": {"$sum": 1},
                "students": {"$push": {"_id": "$_id", "student_id": "$student_id", "created_at": "$created_at"}}
            }},
            {"$match": {"count": {"$gt": 1}}}
        ]

        student_id_duplicates = await students_collection.aggregate(pipeline).to_list(None)

        for dup_group in student_id_duplicates:
            # Sort by creation date, keep the oldest
            dup_group["students"].sort(key=lambda x: x.get("created_at", datetime.min))
            oldest = dup_group["students"][0]
            duplicates_to_fix = dup_group["students"][1:]

            # Append suffix to duplicate student IDs
            for i, dup in enumerate(duplicates_to_fix):
                new_student_id = f"{dup['student_id']}_DUP{i+1}"
                await students_collection.update_one(
                    {"_id": dup["_id"]},
                    {"$set": {"student_id": new_student_id}}
                )
                resolved_count += 1

        # Resolve identity duplicates
        print("🔧 Resolving identity duplicates...")
        pipeline = [
            {"$match": {
                "first_name": {"$ne": "", "$exists": true},
                "branch_id": {"$exists": true}
            }},
            {"$group": {
                "_id": {
                    "first_name": {"$toLower": "$first_name"},
                    "father_name": {"$toLower": {"$ifNull": ["$father_name", ""]}},
                    "grandfather_name": {"$toLower": {"$ifNull": ["$grandfather_name", ""]}},
                    "branch_id": "$branch_id"
                },
                "count": {"$sum": 1},
                "students": {"$push": {
                    "_id": "$_id",
                    "student_id": "$student_id",
                    "first_name": "$first_name",
                    "father_name": "$father_name",
                    "grandfather_name": "$grandfather_name",
                    "created_at": "$created_at"
                }}
            }},
            {"$match": {"count": {"$gt": 1}}}
        ]

        identity_duplicates = await students_collection.aggregate(pipeline).to_list(None)

        for dup_group in identity_duplicates:
            # Sort by creation date, keep the oldest
            dup_group["students"].sort(key=lambda x: x.get("created_at", datetime.min))
            oldest = dup_group["students"][0]
            duplicates_to_fix = dup_group["students"][1:]

            # Add suffix to grandfather name to make unique
            for i, dup in enumerate(duplicates_to_fix):
                suffix = f" Jr.{i+1}" if dup.get("grandfather_name") else f" (Duplicate {i+1})"
                new_grandfather_name = dup.get("grandfather_name", "") + suffix
                await students_collection.update_one(
                    {"_id": dup["_id"]},
                    {"$set": {"grandfather_name": new_grandfather_name}}
                )
                resolved_count += 1

        print(f"✅ Resolved {resolved_count} duplicate records")
        return True

    except Exception as e:
        print(f"❌ Error resolving duplicates: {e}")
        return False

    finally:
        # Close connection
        if 'client' in locals():
            client.close()

async def main():
    """Main function"""

    import argparse
    parser = argparse.ArgumentParser(description="Create student indexes for duplicate prevention")
    parser.add_argument("--check-only", action="store_true", help="Only check for duplicates, don't create indexes")
    parser.add_argument("--resolve-duplicates", action="store_true", help="Resolve duplicates before creating indexes")
    parser.add_argument("--force", action="store_true", help="Force index creation even with duplicates")

    args = parser.parse_args()

    print("🎯 Student Database Index Creation Tool")
    print("=" * 50)

    # Check for existing duplicates
    no_duplicates = await check_existing_duplicates()

    if args.check_only:
        print("\n🏁 Check complete - exiting")
        return

    # Resolve duplicates if requested
    if args.resolve_duplicates and not no_duplicates:
        print("\n🔧 Resolving duplicates before index creation...")
        if await resolve_duplicates():
            print("✅ Duplicates resolved successfully")
            no_duplicates = True
        else:
            print("❌ Failed to resolve duplicates")
            return

    # Create indexes
    if no_duplicates or args.force:
        print("\n🚀 Proceeding with index creation...")
        await create_student_indexes()
    else:
        print("\n⚠️  Skipping index creation due to existing duplicates")
        print("   Use --resolve-duplicates to fix them or --force to proceed anyway")

if __name__ == "__main__":
    asyncio.run(main())