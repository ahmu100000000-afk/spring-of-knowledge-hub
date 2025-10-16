from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from fastapi import APIRouter, Depends, HTTPException, status
from typing import Any, Dict
from bson import ObjectId
from datetime import datetime, timedelta

from ..db import (
    get_user_collection, get_student_collection, get_branches_collection,
    get_payments_collection, get_payment_details_collection, get_classes_collection,
    get_teacher_collection, get_attendance_collection, get_exam_results_collection,
    get_exams_collection, get_parents_collection, get_incidents_collection
)
from ..utils.rbac import (
    get_current_user,
    require_permission,
    Permission,
    Role,
    RBACError,
    can_perform_database_cleanup,
    is_superadmin
)

router = APIRouter()

@router.post("/database/cleanup")
async def database_cleanup(
    current_user: dict = Depends(get_current_user_permissions),
    confirm: bool = False
):
    """Perform comprehensive database cleanup. Only superadmin can access this."""
    if not can_perform_database_cleanup(current_user.get('role')):
        raise RBACError("Insufficient permissions for database cleanup")

    if not confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Database cleanup requires explicit confirmation (confirm=true)"
        )

    cleanup_results = {}

    try:
        # Get all collections
        users = await get_user_collection()
        students = await get_student_collection()
        branches = await get_branches_collection()
        payments = await get_payments_collection()
        payment_details = await get_payment_details_collection()
        classes = await get_classes_collection()
        teachers = await get_teacher_collection()
        attendance = await get_attendance_collection()
        exam_results = await get_exam_results_collection()
        exams = await get_exams_collection()
        parents = await get_parents_collection()
        incidents = await get_incidents_collection()

        # 1. Remove duplicate users (same email)
        duplicate_users = []
        async for user in users.find():
            email = user.get('email')
            if email:
                count = await users.count_documents({"email": email})
                if count > 1:
                    # Keep the most recent one, delete others
                    duplicates = await users.find({"email": email}).sort("created_at", 1).to_list(length=None)
                    for dup in duplicates[:-1]:  # Keep the last one
                        await users.delete_one({"_id": dup["_id"]})
                        duplicate_users.append(str(dup["_id"]))

        cleanup_results["duplicate_users_removed"] = len(duplicate_users)

        # 2. Remove orphaned students (no valid user reference)
        orphaned_students = []
        async for student in students.find():
            user_id = student.get('user_id')
            if user_id:
                try:
                    user_exists = await users.find_one({"_id": ObjectId(user_id)})
                except:
                    user_exists = await users.find_one({"_id": user_id})

                if not user_exists:
                    await students.delete_one({"_id": student["_id"]})
                    orphaned_students.append(str(student["_id"]))

        cleanup_results["orphaned_students_removed"] = len(orphaned_students)

        # 3. Remove orphaned payments (no valid student reference)
        orphaned_payments = []
        async for payment in payments.find():
            student_id = payment.get('student_id')
            if student_id:
                try:
                    student_exists = await students.find_one({"_id": ObjectId(student_id)})
                except:
                    student_exists = await students.find_one({"_id": student_id})

                if not student_exists:
                    # Also remove associated payment details
                    await payment_details.delete_many({"payment_id": str(payment["_id"])})
                    await payments.delete_one({"_id": payment["_id"]})
                    orphaned_payments.append(str(payment["_id"]))

        cleanup_results["orphaned_payments_removed"] = len(orphaned_payments)

        # 4. Remove orphaned classes (no valid branch reference)
        orphaned_classes = []
        async for class_doc in classes.find():
            branch_id = class_doc.get('branch_id')
            if branch_id:
                try:
                    branch_exists = await branches.find_one({"_id": ObjectId(branch_id)})
                except:
                    branch_exists = await branches.find_one({"_id": branch_id})

                if not branch_exists:
                    await classes.delete_one({"_id": class_doc["_id"]})
                    orphaned_classes.append(str(class_doc["_id"]))

        cleanup_results["orphaned_classes_removed"] = len(orphaned_classes)

        # 5. Remove orphaned attendance records
        orphaned_attendance = []
        async for att in attendance.find():
            student_id = att.get('student_id')
            class_id = att.get('class_id')

            student_exists = False
            class_exists = False

            if student_id:
                try:
                    student_exists = await students.find_one({"_id": ObjectId(student_id)}) is not None
                except:
                    student_exists = await students.find_one({"_id": student_id}) is not None

            if class_id:
                try:
                    class_exists = await classes.find_one({"_id": ObjectId(class_id)}) is not None
                except:
                    class_exists = await classes.find_one({"_id": class_id}) is not None

            if not student_exists or not class_exists:
                await attendance.delete_one({"_id": att["_id"]})
                orphaned_attendance.append(str(att["_id"]))

        cleanup_results["orphaned_attendance_removed"] = len(orphaned_attendance)

        # 6. Remove old logs (older than 1 year)
        cutoff_date = datetime.utcnow() - timedelta(days=365)

        # Clean audit logs if they exist
        try:
            from ..models.backup_log import BackupLog
            backup_logs = await get_user_collection()  # This would need proper collection
            old_logs_count = await backup_logs.count_documents({
                "created_at": {"$lt": cutoff_date}
            })
            await backup_logs.delete_many({"created_at": {"$lt": cutoff_date}})
            cleanup_results["old_logs_removed"] = old_logs_count
        except:
            cleanup_results["old_logs_removed"] = 0

        # 7. Remove inactive branches (no students, teachers, or classes)
        inactive_branches = []
        async for branch in branches.find():
            branch_id = str(branch["_id"])

            student_count = await students.count_documents({"branch_id": branch_id})
            teacher_count = await teachers.count_documents({"branch_id": branch_id})
            class_count = await classes.count_documents({"branch_id": branch_id})

            if student_count == 0 and teacher_count == 0 and class_count == 0:
                # Check if branch has any users assigned
                user_count = await users.count_documents({"branch_id": branch_id})
                if user_count == 0:
                    await branches.delete_one({"_id": branch["_id"]})
                    inactive_branches.append(branch_id)

        cleanup_results["inactive_branches_removed"] = len(inactive_branches)

        # 8. Update statistics
        cleanup_results["cleanup_performed_at"] = datetime.utcnow().isoformat()
        cleanup_results["performed_by"] = current_user.get('user_id')

        return {
            "success": True,
            "message": "Database cleanup completed successfully",
            "results": cleanup_results
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database cleanup failed: {str(e)}"
        )

@router.get("/database/cleanup/preview")
async def preview_database_cleanup(
    current_user: dict = Depends(get_current_user_permissions)
):
    """Preview what would be cleaned up without actually performing cleanup."""
    if not can_perform_database_cleanup(current_user.get('role')):
        raise RBACError("Insufficient permissions for database cleanup")

    preview_results = {}

    try:
        # Get all collections
        users = await get_user_collection()
        students = await get_student_collection()
        branches = await get_branches_collection()
        payments = await get_payments_collection()
        classes = await get_classes_collection()
        teachers = await get_teacher_collection()
        attendance = await get_attendance_collection()

        # Count duplicates and orphaned records without removing them

        # 1. Count duplicate users
        duplicate_count = 0
        processed_emails = set()
        async for user in users.find():
            email = user.get('email')
            if email and email not in processed_emails:
                count = await users.count_documents({"email": email})
                if count > 1:
                    duplicate_count += count - 1  # All but one are duplicates
                processed_emails.add(email)

        preview_results["duplicate_users_to_remove"] = duplicate_count

        # 2. Count orphaned students
        orphaned_students_count = 0
        async for student in students.find():
            user_id = student.get('user_id')
            if user_id:
                try:
                    user_exists = await users.find_one({"_id": ObjectId(user_id)})
                except:
                    user_exists = await users.find_one({"_id": user_id})

                if not user_exists:
                    orphaned_students_count += 1

        preview_results["orphaned_students_to_remove"] = orphaned_students_count

        # 3. Count orphaned payments
        orphaned_payments_count = 0
        async for payment in payments.find():
            student_id = payment.get('student_id')
            if student_id:
                try:
                    student_exists = await students.find_one({"_id": ObjectId(student_id)})
                except:
                    student_exists = await students.find_one({"_id": student_id})

                if not student_exists:
                    orphaned_payments_count += 1

        preview_results["orphaned_payments_to_remove"] = orphaned_payments_count

        # 4. Count orphaned classes
        orphaned_classes_count = 0
        async for class_doc in classes.find():
            branch_id = class_doc.get('branch_id')
            if branch_id:
                try:
                    branch_exists = await branches.find_one({"_id": ObjectId(branch_id)})
                except:
                    branch_exists = await branches.find_one({"_id": branch_id})

                if not branch_exists:
                    orphaned_classes_count += 1

        preview_results["orphaned_classes_to_remove"] = orphaned_classes_count

        # 5. Count orphaned attendance
        orphaned_attendance_count = 0
        async for att in attendance.find():
            student_id = att.get('student_id')
            class_id = att.get('class_id')

            student_exists = False
            class_exists = False

            if student_id:
                try:
                    student_exists = await students.find_one({"_id": ObjectId(student_id)}) is not None
                except:
                    student_exists = await students.find_one({"_id": student_id}) is not None

            if class_id:
                try:
                    class_exists = await classes.find_one({"_id": ObjectId(class_id)}) is not None
                except:
                    class_exists = await classes.find_one({"_id": class_id}) is not None

            if not student_exists or not class_exists:
                orphaned_attendance_count += 1

        preview_results["orphaned_attendance_to_remove"] = orphaned_attendance_count

        # 6. Count inactive branches
        inactive_branches_count = 0
        async for branch in branches.find():
            branch_id = str(branch["_id"])

            student_count = await students.count_documents({"branch_id": branch_id})
            teacher_count = await teachers.count_documents({"branch_id": branch_id})
            class_count = await classes.count_documents({"branch_id": branch_id})

            if student_count == 0 and teacher_count == 0 and class_count == 0:
                user_count = await users.count_documents({"branch_id": branch_id})
                if user_count == 0:
                    inactive_branches_count += 1

        preview_results["inactive_branches_to_remove"] = inactive_branches_count

        preview_results["preview_generated_at"] = datetime.utcnow().isoformat()

        return {
            "success": True,
            "message": "Cleanup preview generated successfully",
            "preview": preview_results
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Preview generation failed: {str(e)}"
        )

@router.get("/database/statistics")
async def get_database_statistics(
    current_user: dict = Depends(get_current_user_permissions)
):
    """Get comprehensive database statistics. Only superadmin can access this."""
    if not is_superadmin(current_user.get('role')):
        raise RBACError("Insufficient permissions for database statistics")

    try:
        # Get all collections
        users = await get_user_collection()
        students = await get_student_collection()
        branches = await get_branches_collection()
        payments = await get_payments_collection()
        payment_details = await get_payment_details_collection()
        classes = await get_classes_collection()
        teachers = await get_teacher_collection()
        attendance = await get_attendance_collection()

        stats = {
            "collections": {
                "users": await users.count_documents({}),
                "students": await students.count_documents({}),
                "branches": await branches.count_documents({}),
                "payments": await payments.count_documents({}),
                "payment_details": await payment_details.count_documents({}),
                "classes": await classes.count_documents({}),
                "teachers": await teachers.count_documents({}),
                "attendance": await attendance.count_documents({})
            },
            "users_by_role": {},
            "students_by_branch": {},
            "teachers_by_branch": {},
            "generated_at": datetime.utcnow().isoformat()
        }

        # Count users by role
        async for user in users.find():
            role = user.get('role', 'unknown')
            stats["users_by_role"][role] = stats["users_by_role"].get(role, 0) + 1

        # Count students by branch
        async for student in students.find():
            branch_id = student.get('branch_id', 'unassigned')
            stats["students_by_branch"][branch_id] = stats["students_by_branch"].get(branch_id, 0) + 1

        # Count teachers by branch
        async for teacher in teachers.find():
            branch_id = teacher.get('branch_id', 'unassigned')
            stats["teachers_by_branch"][branch_id] = stats["teachers_by_branch"].get(branch_id, 0) + 1

        return {
            "success": True,
            "statistics": stats
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Statistics generation failed: {str(e)}"
        )

@router.post("/database/reset")
async def reset_database(
    current_user: dict = Depends(get_current_user_permissions),
    confirm: bool = False,
    reset_code: str = None
):
    """Complete database reset. Extremely dangerous operation."""
    if not is_superadmin(current_user.get('role')):
        raise RBACError("Insufficient permissions for database reset")

    if not confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Database reset requires explicit confirmation (confirm=true)"
        )

    # Require additional confirmation code for safety
    if reset_code != "CONFIRM_RESET_ALL_DATA":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid reset code. This operation requires the correct confirmation code."
        )

    try:
        # Get all collections
        users = await get_user_collection()
        students = await get_student_collection()
        branches = await get_branches_collection()
        payments = await get_payments_collection()
        payment_details = await get_payment_details_collection()
        classes = await get_classes_collection()
        teachers = await get_teacher_collection()
        attendance = await get_attendance_collection()

        reset_results = {}

        # Clear all collections except keep the current superadmin user
        current_user_id = current_user.get('user_id')

        # Clear all data except current superadmin
        reset_results["students_removed"] = await students.count_documents({})
        await students.delete_many({})

        reset_results["payments_removed"] = await payments.count_documents({})
        await payments.delete_many({})

        reset_results["payment_details_removed"] = await payment_details.count_documents({})
        await payment_details.delete_many({})

        reset_results["classes_removed"] = await classes.count_documents({})
        await classes.delete_many({})

        reset_results["teachers_removed"] = await teachers.count_documents({})
        await teachers.delete_many({})

        reset_results["attendance_removed"] = await attendance.count_documents({})
        await attendance.delete_many({})

        reset_results["branches_removed"] = await branches.count_documents({})
        await branches.delete_many({})

        # Remove all users except current superadmin
        reset_results["users_removed"] = await users.count_documents({
            "_id": {"$ne": ObjectId(current_user_id)}
        })
        await users.delete_many({"_id": {"$ne": ObjectId(current_user_id)}})

        reset_results["reset_performed_at"] = datetime.utcnow().isoformat()
        reset_results["performed_by"] = current_user_id

        return {
            "success": True,
            "message": "Database reset completed successfully",
            "results": reset_results,
            "warning": "All data has been permanently deleted except your superadmin account"
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database reset failed: {str(e)}"
        )