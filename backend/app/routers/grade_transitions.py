"""
Grade Transition Management API routes with dynamic RBAC and audit logging
"""
from typing import List, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from bson import ObjectId
from datetime import datetime, time

from ..db import get_db
from ..models.grade_transition import GradeTransitionCreate, GradeTransition
from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from ..utils.audit_logger import get_audit_logger, AuditAction, AuditSeverity

router = APIRouter()

# Permission checkers for different operations
class GradeTransitionPermissionChecker:
    """Permission checker with admin role fallback for grade transitions"""

    def __init__(self, permissions: List[str]):
        self.permissions = permissions

    async def __call__(
        self,
        current_user: dict = Depends(get_current_user_permissions),
        db = Depends(get_db)
    ) -> dict:
        """Check permissions with admin fallback"""
        try:
            if not current_user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required"
                )

            # Allow superadmin and superadmin roles
            user_role = current_user.get('role', '').lower()
            admin_roles = ['superadmin', 'super_super_admin', 'superadmin', 'super_admin']

            if user_role in admin_roles:
                return current_user

            # For non-admin users, check dynamic RBAC permissions
            user_permissions = set(current_user.get('permissions', []))
            required_permissions = set(self.permissions)

            missing = required_permissions - user_permissions
            if missing:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied. Missing permissions: {', '.join(missing)}"
                )

            return current_user

        except HTTPException:
            raise
        except Exception as e:
            print(f"ERROR: Unexpected error in GradeTransitionPermissionChecker: {e}")
            import traceback
            traceback.print_exc()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permission check failed"
            )


# Grade progression mapping
GRADE_PROGRESSION = {
    'pre_k': 'kg',
    'kg': 'grade_1',
    'grade_1': 'grade_2',
    'grade_2': 'grade_3',
    'grade_3': 'grade_4',
    'grade_4': 'grade_5',
    'grade_5': 'grade_6',
    'grade_6': 'grade_7',
    'grade_7': 'grade_8',
    'grade_8': 'grade_9',
    'grade_9': 'grade_10',
    'grade_10': 'grade_11',
    'grade_11': 'grade_12',
    'grade_12': 'graduated'
}


@router.get("/preview/transition", response_model=List[dict])
async def preview_grade_transition(
    db=Depends(get_db),
    current_user=Depends(GradeTransitionPermissionChecker(["grade.transition.preview", "grade.manage"]))
):
    """
    Preview what will happen during grade transition
    Shows which students will transition, graduate, and which classes will be created
    """
    audit_logger = get_audit_logger()

    try:
        students_collection = db.students
        grade_levels_collection = db.grade_levels
        classes_collection = db.classes

        # Get only active students
        active_students = await students_collection.find({"status": "Active"}).to_list(length=None)

        # Get grade levels for mapping
        grade_level_map = {}
        async for grade_level in grade_levels_collection.find():
            grade_level_map[grade_level.get("grade")] = grade_level

        # Get existing classes for reference
        existing_classes = {}
        async for class_item in classes_collection.find():
            grade = grade_level_map.get(class_item.get("grade_level_id", ""), {}).get("grade", "")
            branch = class_item.get("branch_id", "")
            key = f"{grade}_{branch}"
            if key not in existing_classes:
                existing_classes[key] = []
            existing_classes[key].append(class_item)

        # Count students per grade and branch for preview
        grade_branch_counts = {}
        for student in active_students:
            current_grade = student.get("grade_level", "")
            next_grade = GRADE_PROGRESSION.get(current_grade, current_grade)
            if next_grade != "graduated":
                branch_id = student.get("branch_id", "")
                key = f"{next_grade}_{branch_id}"
                grade_branch_counts[key] = grade_branch_counts.get(key, 0) + 1

        preview = []
        for student in active_students:
            current_grade = student.get("grade_level", "")
            next_grade = GRADE_PROGRESSION.get(current_grade, current_grade)

            # Check if class will be created for non-graduating students
            will_create_class = False
            new_class_name = None
            if next_grade != "graduated":
                branch_id = student.get("branch_id", "")
                key = f"{next_grade}_{branch_id}"
                existing_class_list = existing_classes.get(key, [])
                will_create_class = len(existing_class_list) == 0

                # Predict new class name based on current class
                if will_create_class and student.get("class_id"):
                    current_class_doc = await classes_collection.find_one({"_id": ObjectId(student.get("class_id"))})
                    if current_class_doc:
                        current_class_name = current_class_doc.get("class_name", "")
                        # Extract letter from current class name
                        class_letter = "A"
                        if " - " in current_class_name:
                            class_letter = current_class_name.split(" - ")[-1]
                        elif len(current_class_name) > 1 and current_class_name[-1].isalpha():
                            class_letter = current_class_name[-1]

                        # Create predicted class name
                        grade_display = next_grade.upper().replace('_', ' ')
                        if not grade_display.startswith('GRADE '):
                            if grade_display == 'KG':
                                grade_display = 'KG'
                            elif grade_display == 'PRE K':
                                grade_display = 'PRE-K'

                        new_class_name = f"{grade_display} - {class_letter}"

            # Get student count for this grade/branch
            students_in_class = 0
            if next_grade != "graduated":
                branch_id = student.get("branch_id", "")
                key = f"{next_grade}_{branch_id}"
                students_in_class = grade_branch_counts.get(key, 0)

            preview.append({
                "student_id": str(student["_id"]),
                "student_name": f"{student.get('first_name', '')} {student.get('last_name', '')}",
                "current_grade": current_grade,
                "next_grade": next_grade,
                "action": "Will Graduate" if next_grade == "graduated" else "Will Transition",
                "branch_id": student.get("branch_id"),
                "current_class": student.get("class_id"),
                "will_remove_from_class": bool(student.get("class_id")),
                "will_create_class": will_create_class,
                "new_class_name": new_class_name,
                "students_in_class": students_in_class
            })

        # Log preview access
        await audit_logger.log_event(
            action=AuditAction.READ,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            resource_type="grade_transition",
            resource_id="preview",
            details={
                "action": "preview_generated",
                "total_students": len(active_students),
                "students_to_transition": len([p for p in preview if p["action"] == "Will Transition"]),
                "students_to_graduate": len([p for p in preview if p["action"] == "Will Graduate"])
            },
            severity=AuditSeverity.INFO
        )

        return preview

    except Exception as e:
        await audit_logger.log_event(
            action=AuditAction.READ,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            resource_type="grade_transition",
            resource_id="preview",
            details={"action": "preview_failed", "error": str(e)},
            severity=AuditSeverity.ERROR,
            success=False,
            error_message=str(e)
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate grade transition preview: {str(e)}"
        )


@router.post("/execute/transition", response_model=dict)
async def execute_grade_transition(
    db=Depends(get_db),
    current_user=Depends(GradeTransitionPermissionChecker(["grade.transition.execute", "grade.manage"]))
):
    """
    Execute grade transition for all active students
    This will:
    - Move students to the next grade level
    - Mark 12th graders as graduated
    - Create new classes as needed
    - Update class enrollments
    """
    audit_logger = get_audit_logger()

    try:
        students_collection = db.students
        grade_levels_collection = db.grade_levels
        classes_collection = db.classes
        transitions_collection = db.grade_transitions

        # Get only active students
        active_students = await students_collection.find({"status": "Active"}).to_list(length=None)

        if not active_students:
            return {
                "message": "No active students found for transition",
                "students_transitioned": 0,
                "students_graduated": 0,
                "total_processed": 0,
                "results": []
            }

        # Get grade levels for mapping
        grade_level_map = {}
        async for grade_level in grade_levels_collection.find():
            grade_level_map[grade_level.get("grade")] = grade_level

        # Get existing classes for reference
        existing_classes = {}
        async for class_item in classes_collection.find():
            grade = grade_level_map.get(class_item.get("grade_level_id", ""), {}).get("grade", "")
            branch = class_item.get("branch_id", "")
            key = f"{grade}_{branch}"
            if key not in existing_classes:
                existing_classes[key] = []
            existing_classes[key].append(class_item)

        transitioned_count = 0
        graduated_count = 0
        results = []

        # Count students per section for capacity planning
        # Key: (next_grade, branch_id, current_class_name) -> count
        section_counts = {}
        for student in active_students:
            current_grade = student.get("grade_level", "")
            next_grade = GRADE_PROGRESSION.get(current_grade, current_grade)
            if next_grade != "graduated":
                branch_id = student.get("branch_id", "")
                current_class_id = student.get("class_id")
                current_class_name = None

                # Get current class name to preserve section
                if current_class_id:
                    current_class_doc = await classes_collection.find_one({"_id": ObjectId(current_class_id)})
                    if current_class_doc:
                        current_class_name = current_class_doc.get("class_name")

                key = (next_grade, branch_id, current_class_name)
                section_counts[key] = section_counts.get(key, 0) + 1

        # Track class mappings to ensure consistency
        class_mappings = {}

        # Helper function to get or create class with section matching
        async def get_or_create_class(grade: str, branch_id: str, students_in_section: int = 0, current_class_name: str = None):
            if grade == "graduated":
                return None

            # Find grade level ID - handle both formats (grade_3 and Grade 3)
            grade_level_id = None

            # Convert grade format for matching
            # grade_3 → Grade 3, grade_1 → Grade 1, etc.
            grade_formatted = grade.replace('_', ' ').title() if '_' in grade else grade

            for gl_data in grade_level_map.values():
                gl_grade = gl_data.get("grade", "")
                # Try exact match first, then formatted match
                if gl_grade == grade or gl_grade == grade_formatted:
                    grade_level_id = str(gl_data.get("_id"))
                    break

            if not grade_level_id:
                print(f"ERROR: Could not find grade_level_id for grade: {grade} (formatted: {grade_formatted})")
                print(f"Available grades: {[gl.get('grade') for gl in grade_level_map.values()]}")
                return None

            # Determine class letter/section from current class
            class_letter = "A"
            if current_class_name:
                if " - " in current_class_name:
                    class_letter = current_class_name.split(" - ")[-1].strip()
                elif len(current_class_name) > 1 and current_class_name[-1].isalpha():
                    class_letter = current_class_name[-1]

            # Check if class with same section exists
            key = f"{grade}_{branch_id}"
            existing_class_list = existing_classes.get(key, [])

            grade_display = grade.upper().replace('_', ' ')
            target_class_name = f"{grade_display} - {class_letter}"

            # Look for existing class with matching section
            for existing_class in existing_class_list:
                if existing_class.get("class_name") == target_class_name:
                    return str(existing_class["_id"])

            # Create new class with the section
            academic_year = f"{datetime.utcnow().year}-{datetime.utcnow().year + 1}"
            # Use 30 as default, but expand if this specific section has more students
            max_capacity = max(students_in_section, 30)

            new_class = {
                "grade_level_id": grade_level_id,
                "class_name": target_class_name,
                "max_capacity": max_capacity,
                "current_enrollment": 0,
                "academic_year": academic_year,
                "branch_id": branch_id,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }

            result = await classes_collection.insert_one(new_class)
            new_class_id = str(result.inserted_id)

            # Add to existing_classes cache for future lookups
            if key not in existing_classes:
                existing_classes[key] = []
            new_class["_id"] = result.inserted_id
            existing_classes[key].append(new_class)

            return new_class_id

        # Process each student
        for student in active_students:
            current_grade = student.get("grade_level", "")
            next_grade = GRADE_PROGRESSION.get(current_grade, current_grade)

            # Remove from current class
            current_class_id = student.get("class_id")
            current_class_name = None

            if current_class_id:
                current_class_doc = await classes_collection.find_one({"_id": ObjectId(current_class_id)})
                if current_class_doc:
                    current_class_name = current_class_doc.get("class_name")

                await classes_collection.update_one(
                    {"_id": ObjectId(current_class_id)},
                    {"$inc": {"current_enrollment": -1}}
                )

            if next_grade == "graduated":
                # Graduate the student
                await students_collection.update_one(
                    {"_id": student["_id"]},
                    {
                        "$set": {
                            "status": "graduated",
                            "class_id": None,
                            "graduated_at": datetime.utcnow(),
                            "updated_at": datetime.utcnow()
                        }
                    }
                )
                graduated_count += 1
                results.append({
                    "student_id": str(student["_id"]),
                    "student_name": f"{student.get('first_name', '')} {student.get('last_name', '')}",
                    "status": "Graduated",
                    "previous_grade": current_grade,
                    "new_grade": "graduated",
                    "removed_from_class": current_class_id
                })
            else:
                # Transition to next grade
                branch_id = student.get("branch_id")

                mapping_key = (next_grade, branch_id, current_class_name)
                if mapping_key in class_mappings:
                    new_class_id = class_mappings[mapping_key]
                else:
                    # Get the count of students transitioning to this specific section
                    students_in_section = section_counts.get(mapping_key, 0)
                    new_class_id = await get_or_create_class(next_grade, branch_id, students_in_section, current_class_name)
                    class_mappings[mapping_key] = new_class_id

                await students_collection.update_one(
                    {"_id": student["_id"]},
                    {
                        "$set": {
                            "grade_level": next_grade,
                            "class_id": new_class_id,
                            "updated_at": datetime.utcnow()
                        }
                    }
                )

                if new_class_id:
                    await classes_collection.update_one(
                        {"_id": ObjectId(new_class_id)},
                        {"$inc": {"current_enrollment": 1}}
                    )

                transitioned_count += 1
                results.append({
                    "student_id": str(student["_id"]),
                    "student_name": f"{student.get('first_name', '')} {student.get('last_name', '')}",
                    "status": "Transitioned",
                    "previous_grade": current_grade,
                    "new_grade": next_grade,
                    "removed_from_class": current_class_id,
                    "assigned_to_class": new_class_id
                })

        # Create transition record
        transition_record = {
            "academic_year": f"{datetime.utcnow().year}-{datetime.utcnow().year + 1}",
            "transition_date": datetime.utcnow(),
            "students_transitioned": transitioned_count,
            "students_graduated": graduated_count,
            "performed_by": current_user.get("user_id"),
            "notes": f"Automated grade transition performed by {current_user.get('email')}",
            "created_at": datetime.utcnow()
        }

        await transitions_collection.insert_one(transition_record)

        # Log successful transition
        await audit_logger.log_event(
            action=AuditAction.UPDATE,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            resource_type="grade_transition",
            resource_id=str(transition_record.get("_id")),
            details={
                "action": "grade_transition_executed",
                "total_students": len(active_students),
                "students_transitioned": transitioned_count,
                "students_graduated": graduated_count,
                "classes_created": len(class_mappings)
            },
            severity=AuditSeverity.INFO
        )

        return {
            "message": "Grade transition completed successfully",
            "students_transitioned": transitioned_count,
            "students_graduated": graduated_count,
            "total_processed": len(active_students),
            "results": results
        }

    except Exception as e:
        # Log failed transition
        await audit_logger.log_event(
            action=AuditAction.UPDATE,
            user_id=current_user.get("user_id"),
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            resource_type="grade_transition",
            resource_id="execution",
            details={"action": "grade_transition_failed", "error": str(e)},
            severity=AuditSeverity.CRITICAL,
            success=False,
            error_message=str(e)
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to execute grade transition: {str(e)}"
        )


@router.get("/history", response_model=List[dict])
async def get_transition_history(
    limit: int = 10,
    db=Depends(get_db),
    current_user=Depends(GradeTransitionPermissionChecker(["grade.transition.view", "grade.view"]))
):
    """Get history of grade transitions"""
    try:
        transitions_collection = db.grade_transitions

        transitions = await transitions_collection.find().sort("transition_date", -1).limit(limit).to_list(length=limit)

        return [
            {
                "id": str(t["_id"]),
                "academic_year": t.get("academic_year"),
                "transition_date": t.get("transition_date").isoformat() if t.get("transition_date") else None,
                "students_transitioned": t.get("students_transitioned", 0),
                "students_graduated": t.get("students_graduated", 0),
                "performed_by": t.get("performed_by"),
                "notes": t.get("notes"),
                "created_at": t.get("created_at").isoformat() if t.get("created_at") else None
            }
            for t in transitions
        ]
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch transition history: {str(e)}"
        )
