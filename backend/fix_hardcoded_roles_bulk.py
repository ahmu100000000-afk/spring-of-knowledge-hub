#!/usr/bin/env python3
"""
Bulk fix script for replacing hardcoded role checks with PermissionChecker.
This script automates the systematic replacement across multiple router files.
"""

import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

# Define the mapping of endpoints to their required permissions
PERMISSION_MAP = {
    # Attendance endpoints
    "create_attendance": ["attendance.create"],
    "create_bulk_attendance": ["attendance.create"],
    "update_attendance": ["attendance.update"],
    "delete_attendance": ["attendance.delete"],
    "get_attendance_analytics": [],  # Read-only, no permission change
    "get_monthly_attendance_reports": [],  # Read-only
    "export_attendance_report": [],  # Read-only
    "get_class_attendance_report": [],  # Read-only

    # Exam Results endpoints
    "create_exam_result": ["exam.create"],
    "update_exam_result": ["exam.update"],
    "delete_exam_result": ["exam.delete"],

    # Teachers endpoints
    "create_teacher": ["teacher.create"],
    "update_teacher": ["teacher.update"],
    "delete_teacher": ["teacher.delete"],

    # Reports endpoints
    "generate_attendance_report": ["report.create"],
    "generate_comprehensive_report": ["report.create"],

    # Calendar endpoints
    "create_calendar_event": ["calendar.create"],
    "update_calendar_event": ["calendar.update"],
    "delete_calendar_event": ["calendar.delete"],
    "bulk_create_events": ["calendar.create"],
    "sync_calendar_events": ["calendar.update"],

    # Secure Exams endpoints
    "create_secure_exam": ["exam.create"],
    "update_secure_exam": ["exam.update"],
    "delete_secure_exam": ["exam.delete"],

    # Question Bank endpoints
    "create_question": ["exam.create"],
    "update_question": ["exam.update"],
    "delete_question": ["exam.delete"],
    "create_question_bank": ["exam.create"],
    "update_question_bank": ["exam.update"],
    "delete_question_bank": ["exam.delete"],

    # Inventory endpoints
    "create_inventory_item": ["inventory.create"],
    "update_inventory_item": ["inventory.update"],

    # Grade Levels endpoints
    "create_grade_level": ["grade.create"],

    # Teachers Enhanced endpoints
    "create_enhanced_teacher": ["teacher.create"],
}

def find_role_checks(content: str) -> List[Tuple[str, int, str]]:
    """
    Find all hardcoded role checks in the content.
    Returns list of (match, start_pos, check_type) tuples.
    """
    checks = []

    # Pattern for "if current_user.get("role") not in [...]:"
    pattern1 = r'if current_user\.get\("role"\) not in \[[^\]]+\]:'
    for match in re.finditer(pattern1, content):
        checks.append((match.group(), match.start(), 'not_in'))

    # Pattern for "if current_user.get("role") in [...]:"
    pattern2 = r'if current_user\.get\("role"\) in \[[^\]]+\]:'
    for match in re.finditer(pattern2, content):
        checks.append((match.group(), match.start(), 'in'))

    return sorted(checks, key=lambda x: x[1])

def extract_function_name(content: str, check_pos: int) -> str:
    """Extract the function name that contains the role check."""
    # Look backwards from check position to find @router decorator and function def
    before_check = content[:check_pos]

    # Find the most recent function definition
    func_pattern = r'@router\.\w+\([^\)]*\)\s+async def (\w+)\('
    matches = list(re.finditer(func_pattern, before_check))
    if matches:
        return matches[-1].group(1)
    return "unknown"

def replace_dependency_and_check(content: str, func_name: str, permissions: List[str]) -> str:
    """
    Replace the dependency from get_current_user_permissions to PermissionChecker
    and remove the hardcoded role check from the function body.
    """
    # Find the function definition
    func_pattern = rf'(@router\.\w+\([^\)]*\)\s+async def {func_name}\([^{{]+current_user: dict = Depends\()(get_current_user_permissions)(\),?[^)]*\):)'

    def replacement(match):
        perm_list_str = '["' + '", "'.join(permissions) + '"]'
        return f'{match.group(1)}PermissionChecker({perm_list_str}){match.group(3)}'

    content = re.sub(func_pattern, replacement, content, flags=re.DOTALL)

    # Remove the hardcoded check (find it in the function body)
    # Look for the pattern after the function definition
    check_patterns = [
        r'\s+if current_user\.get\("role"\) not in \[[^\]]+\]:\s+raise HTTPException\([^\)]+\)',
        r'\s+if current_user\.get\("role"\) in \[[^\]]+\]:\s+pass',
    ]

    for pattern in check_patterns:
        content = re.sub(pattern, '\n    # Permission check is now handled by PermissionChecker dependency', content)

    return content

def process_file(file_path: Path, dry_run: bool = True) -> Dict:
    """Process a single file and return statistics."""
    stats = {
        "file": str(file_path),
        "checks_found": 0,
        "checks_fixed": 0,
        "functions_modified": [],
        "errors": []
    }

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        original_content = content

        # Find all role checks
        checks = find_role_checks(content)
        stats["checks_found"] = len(checks)

        if not checks:
            print(f"✓ {file_path.name}: No hardcoded role checks found")
            return stats

        print(f"\n{'='*60}")
        print(f"Processing: {file_path.name}")
        print(f"Found {len(checks)} hardcoded role check(s)")

        # For each check, identify the function and apply fix
        fixed_functions = set()
        for check, pos, check_type in checks:
            func_name = extract_function_name(content, pos)
            if func_name in fixed_functions:
                continue  # Already fixed this function

            permissions = PERMISSION_MAP.get(func_name, [])
            if not permissions:
                print(f"  ⚠ {func_name}: No permission mapping defined, skipping")
                stats["errors"].append(f"{func_name}: No permission mapping")
                continue

            print(f"  → {func_name}: Applying permission {permissions}")
            content = replace_dependency_and_check(content, func_name, permissions)
            fixed_functions.add(func_name)
            stats["checks_fixed"] += 1
            stats["functions_modified"].append(func_name)

        # Write back if not dry run and content changed
        if not dry_run and content != original_content:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"✓ {file_path.name}: {len(fixed_functions)} function(s) fixed")
        elif dry_run:
            print(f"✓ {file_path.name}: {len(fixed_functions)} function(s) would be fixed (dry run)")

    except Exception as e:
        print(f"✗ {file_path.name}: Error - {e}")
        stats["errors"].append(str(e))

    return stats

def main():
    """Main execution function."""
    dry_run = "--apply" not in sys.argv

    if dry_run:
        print("="*60)
        print("DRY RUN MODE - No files will be modified")
        print("Add --apply flag to actually modify files")
        print("="*60)

    # Define files to process based on grep analysis
    files_to_process = [
        "app/routers/attendance.py",
        "app/routers/exam_results.py",
        "app/routers/teachers.py",
        "app/routers/reports.py",
        "app/routers/enhanced_calendar.py",
        "app/routers/secure_exams.py",
        "app/routers/question_bank.py",
        "app/routers/inventory.py",
        "app/routers/grade_levels.py",
        "app/routers/teachers_enhanced.py",
    ]

    base_dir = Path(__file__).parent
    all_stats = []

    for file_rel_path in files_to_process:
        file_path = base_dir / file_rel_path
        if not file_path.exists():
            print(f"✗ {file_rel_path}: File not found")
            continue

        stats = process_file(file_path, dry_run=dry_run)
        all_stats.append(stats)

    # Print summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    total_checks = sum(s["checks_found"] for s in all_stats)
    total_fixed = sum(s["checks_fixed"] for s in all_stats)
    total_errors = sum(len(s["errors"]) for s in all_stats)

    print(f"Total files processed: {len(all_stats)}")
    print(f"Total hardcoded checks found: {total_checks}")
    print(f"Total checks fixed: {total_fixed}")
    print(f"Total errors: {total_errors}")

    if total_errors > 0:
        print("\nErrors encountered:")
        for stats in all_stats:
            if stats["errors"]:
                print(f"  {stats['file']}:")
                for error in stats["errors"]:
                    print(f"    - {error}")

    if dry_run:
        print("\nRun with --apply to actually modify files")
    else:
        print("\n✓ All files have been processed")

    return 0 if total_errors == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
