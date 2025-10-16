#!/usr/bin/env python3
"""
Comprehensive RBAC Population Script for School Management System

This script populates:
1. All permissions for all resources in the system
2. All default roles with appropriate permissions
3. Creates a complete RBAC structure ready for production use

Resources covered:
- Core: User, Student, Teacher, Parent, Class
- Academic: Subject, Grade Level, Exam, Question Bank, Timetable, Calendar
- Financial: Payment, Fee, Receipt
- Operations: Attendance, Discipline, Inventory, Transport
- Communication: Notification, Communication, Announcement, Message
- System: RBAC, Branch, Backup, System Settings, Monitoring, Upload, Report
"""

import sys
import os
import asyncio
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = "spring_of_knowledge"


# ============================================================================
# COMPREHENSIVE PERMISSION DEFINITIONS
# ============================================================================

PERMISSION_DEFINITIONS = {
    # ===== CORE USER MANAGEMENT =====
    "user": {
        "create": "Create new users",
        "read": "View user information",
        "update": "Update user information",
        "delete": "Delete users",
        "manage": "Full user management access",
        "view_all": "View all users across branches",
        "view_own": "View own user profile",
        "view_branch": "View users in own branch",
        "export": "Export user data",
        "import": "Import user data"
    },

    # ===== STUDENT MANAGEMENT =====
    "student": {
        "create": "Create new students",
        "read": "View student information",
        "update": "Update student information",
        "delete": "Delete students",
        "manage": "Full student management access",
        "view_all": "View all students across branches",
        "view_own": "View own student profile (for parents)",
        "view_branch": "View students in own branch",
        "export": "Export student data",
        "import": "Import student data",
        "approve": "Approve student registrations",
        "enroll": "Enroll students in classes",
        "transfer": "Transfer students between classes/branches"
    },

    # ===== TEACHER MANAGEMENT =====
    "teacher": {
        "create": "Create new teachers",
        "read": "View teacher information",
        "update": "Update teacher information",
        "delete": "Delete teachers",
        "manage": "Full teacher management access",
        "view_all": "View all teachers across branches",
        "view_branch": "View teachers in own branch",
        "export": "Export teacher data",
        "import": "Import teacher data",
        "assign_class": "Assign teachers to classes",
        "assign_subject": "Assign subjects to teachers"
    },

    # ===== PARENT MANAGEMENT =====
    "parent": {
        "create": "Create parent records",
        "read": "View parent information",
        "update": "Update parent information",
        "delete": "Delete parent records",
        "manage": "Full parent management access",
        "view_all": "View all parents across branches",
        "view_branch": "View parents in own branch",
        "view_own": "View own parent profile",
        "export": "Export parent data",
        "link_student": "Link students to parents",
        "unlink_student": "Unlink students from parents"
    },

    # ===== CLASS MANAGEMENT =====
    "class": {
        "create": "Create new classes",
        "read": "View class information",
        "update": "Update class information",
        "delete": "Delete classes",
        "manage": "Full class management access",
        "view_all": "View all classes across branches",
        "view_own": "View own classes (for teachers/students)",
        "view_branch": "View classes in own branch",
        "export": "Export class data"
    },

    # ===== SUBJECT MANAGEMENT =====
    "subject": {
        "create": "Create new subjects",
        "read": "View subject information",
        "update": "Update subject information",
        "delete": "Delete subjects",
        "manage": "Full subject management access",
        "view_all": "View all subjects across branches",
        "view_branch": "View subjects in own branch",
        "export": "Export subject data",
        "assign": "Assign subjects to teachers/students"
    },

    # ===== GRADE LEVEL MANAGEMENT =====
    "grade_level": {
        "create": "Create new grade levels",
        "read": "View grade level information",
        "update": "Update grade level information",
        "delete": "Delete grade levels",
        "manage": "Full grade level management access",
        "view_all": "View all grade levels across branches",
        "view_branch": "View grade levels in own branch",
        "export": "Export grade level data",
        "import": "Import grade level data (bulk)",
        "transition": "Manage grade level transitions"
    },

    # ===== EXAM MANAGEMENT =====
    "exam": {
        "create": "Create new exams",
        "read": "View exam information",
        "update": "Update exam information",
        "delete": "Delete exams",
        "manage": "Full exam management access",
        "view_all": "View all exams across branches",
        "view_branch": "View exams in own branch",
        "view_own": "View own exams (for students)",
        "export": "Export exam data",
        "publish": "Publish exam results",
        "unpublish": "Unpublish exam results",
        "start": "Start exam sessions",
        "submit": "Submit exam answers",
        "grade": "Grade exam submissions",
        "verify": "Verify exam integrity",
        "monitor": "Monitor exam sessions in real-time",
        "proctor": "Access proctoring features",
        "generate_report": "Generate exam integrity reports"
    },

    # ===== QUESTION BANK MANAGEMENT =====
    "question_bank": {
        "create": "Create question banks",
        "read": "View question banks",
        "update": "Update question banks",
        "delete": "Delete question banks",
        "manage": "Full question bank management access",
        "view_all": "View all question banks across branches",
        "view_branch": "View question banks in own branch",
        "add_questions": "Add questions to question bank",
        "generate_exam": "Generate exams from question bank",
        "view_answers": "View correct answers and answer keys",
        "verify_integrity": "Verify question bank integrity",
        "analytics": "View question bank analytics"
    },

    # ===== TIMETABLE MANAGEMENT =====
    "timetable": {
        "create": "Create timetable entries",
        "read": "View timetable information",
        "update": "Update timetable entries",
        "delete": "Delete timetable entries",
        "manage": "Full timetable management access",
        "view_all": "View all timetables across branches",
        "view_branch": "View timetables in own branch",
        "view_own": "View own timetable",
        "export": "Export timetable data",
        "generate": "Generate timetable schedules"
    },

    # ===== CALENDAR/EVENT MANAGEMENT =====
    "calendar": {
        "create": "Create calendar events",
        "read": "View calendar events",
        "update": "Update calendar events",
        "delete": "Delete calendar events",
        "manage": "Full calendar management access",
        "view_all": "View all calendar events across branches",
        "view_branch": "View calendar events in own branch",
        "export": "Export calendar data",
        "sync": "Sync calendar events"
    },

    # ===== PAYMENT MANAGEMENT =====
    "payment": {
        "create": "Create new payments",
        "read": "View payment information",
        "update": "Update payment information",
        "delete": "Delete payments",
        "manage": "Full payment management access",
        "view_all": "View all payments across branches",
        "view_own": "View own payments",
        "view_branch": "View payments in own branch",
        "export": "Export payment data",
        "import": "Import payment data",
        "approve": "Approve payments",
        "reject": "Reject payments",
        "generate": "Generate payment reports",
        "generate_receipt": "Generate payment receipts",
        "bulk_import": "Bulk import payments",
        "reconcile": "Reconcile payments",
        "refund": "Process payment refunds"
    },

    # ===== FEE MANAGEMENT =====
    "fee": {
        "create": "Create fee categories",
        "read": "View fee information",
        "update": "Update fee categories",
        "delete": "Delete fee categories",
        "manage": "Full fee management access",
        "view_all": "View all fees across branches",
        "view_branch": "View fees in own branch",
        "export": "Export fee data",
        "import": "Import fee data (bulk)",
        "activate": "Activate fee categories",
        "deactivate": "Deactivate fee categories"
    },

    # ===== RECEIPT MANAGEMENT =====
    "receipt": {
        "create": "Create payment receipts",
        "read": "View receipts",
        "update": "Update receipt information",
        "delete": "Delete receipts",
        "manage": "Full receipt management access",
        "view_all": "View all receipts across branches",
        "view_branch": "View receipts in own branch",
        "view_own": "View own receipts",
        "generate": "Generate payment receipts",
        "download": "Download receipt files",
        "resend": "Resend receipts via email/SMS",
        "bulk_generate": "Generate receipts in bulk"
    },

    # ===== ATTENDANCE MANAGEMENT =====
    "attendance": {
        "create": "Record attendance",
        "read": "View attendance records",
        "update": "Update attendance records",
        "delete": "Delete attendance records",
        "manage": "Full attendance management access",
        "view_all": "View all attendance across branches",
        "view_own": "View own attendance",
        "view_branch": "View attendance in own branch",
        "export": "Export attendance data",
        "import": "Import attendance data",
        "generate": "Generate attendance reports"
    },

    # ===== GRADE MANAGEMENT =====
    "grade": {
        "create": "Create grade entries",
        "read": "View grades",
        "update": "Update grades",
        "delete": "Delete grades",
        "manage": "Full grade management access",
        "view_all": "View all grades across branches",
        "view_own": "View own grades",
        "view_branch": "View grades in own branch",
        "export": "Export grade data",
        "import": "Import grade data",
        "generate": "Generate grade reports",
        "approve": "Approve grades"
    },

    # ===== DISCIPLINE MANAGEMENT =====
    "discipline": {
        "create": "Record discipline incidents",
        "read": "View discipline records",
        "update": "Update discipline records",
        "delete": "Delete discipline records",
        "manage": "Full discipline management access",
        "view_all": "View all discipline records across branches",
        "view_branch": "View discipline records in own branch",
        "view_own": "View own discipline records",
        "export": "Export discipline data",
        "approve": "Approve discipline actions"
    },

    # ===== BEHAVIOR MANAGEMENT =====
    "behavior": {
        "create": "Record behavior incidents",
        "read": "View behavior records",
        "update": "Update behavior records",
        "delete": "Delete behavior records",
        "manage": "Full behavior management access",
        "view_all": "View all behavior records across branches",
        "view_own": "View own behavior records",
        "view_branch": "View behavior records in own branch",
        "export": "Export behavior data",
        "approve": "Approve behavior actions",
        "reject": "Reject behavior actions"
    },

    # ===== INVENTORY MANAGEMENT =====
    "inventory": {
        "create": "Create inventory items",
        "read": "View inventory",
        "update": "Update inventory items",
        "delete": "Delete inventory items",
        "manage": "Full inventory management access",
        "view_all": "View all inventory across branches",
        "view_branch": "View inventory in own branch",
        "export": "Export inventory data",
        "import": "Import inventory data",
        "approve": "Approve inventory requests"
    },

    # ===== TRANSPORT MANAGEMENT =====
    "transport": {
        "create": "Create transport records",
        "read": "View transport information",
        "update": "Update transport records",
        "delete": "Delete transport records",
        "manage": "Full transport management access",
        "view_all": "View all transport across branches",
        "view_branch": "View transport in own branch",
        "export": "Export transport data"
    },

    # ===== NOTIFICATION MANAGEMENT =====
    "notification": {
        "create": "Create notifications",
        "read": "View notifications",
        "update": "Update notifications",
        "delete": "Delete notifications",
        "manage": "Full notification management access",
        "view_all": "View all notifications across branches",
        "view_own": "View own notifications",
        "view_branch": "View notifications in own branch",
        "send": "Send notifications",
        "broadcast": "Broadcast system-wide notifications",
        "mark_read": "Mark notifications as read"
    },

    # ===== COMMUNICATION MANAGEMENT =====
    "communication": {
        "create": "Create communications",
        "read": "View communications",
        "update": "Update communications",
        "delete": "Delete communications",
        "manage": "Full communication management access",
        "view_all": "View all communications across branches",
        "view_branch": "View communications in own branch",
        "send": "Send communications",
        "broadcast": "Broadcast communications"
    },

    # ===== ANNOUNCEMENT MANAGEMENT =====
    "announcement": {
        "create": "Create announcements",
        "read": "View announcements",
        "update": "Update announcements",
        "delete": "Delete announcements",
        "manage": "Full announcement management access",
        "view_all": "View all announcements across branches",
        "view_branch": "View announcements in own branch",
        "send": "Send announcements",
        "approve": "Approve announcements"
    },

    # ===== MESSAGE MANAGEMENT =====
    "message": {
        "create": "Create messages",
        "read": "View messages",
        "update": "Update messages",
        "delete": "Delete messages",
        "manage": "Full message management access",
        "view_all": "View all messages across branches",
        "view_own": "View own messages",
        "view_branch": "View messages in own branch",
        "send": "Send messages"
    },

    # ===== REPORT MANAGEMENT =====
    "report": {
        "create": "Create reports",
        "read": "View reports",
        "update": "Update reports",
        "delete": "Delete reports",
        "manage": "Full report management access",
        "view_all": "View all reports across branches",
        "view_branch": "View reports in own branch",
        "export": "Export reports",
        "generate": "Generate reports",
        "view_daily_collection": "View daily collection reports",
        "view_outstanding_fees": "View outstanding fees reports",
        "view_payment_summary": "View payment summary reports",
        "view_fee_analysis": "View fee category analysis reports",
        "view_student_history": "View student payment history"
    },

    # ===== FILE UPLOAD MANAGEMENT =====
    "upload": {
        "create": "Upload files",
        "read": "View uploaded files",
        "update": "Update file metadata",
        "delete": "Delete uploaded files",
        "manage": "Full file upload management access",
        "view_all": "View all uploaded files across branches",
        "view_branch": "View uploaded files in own branch",
        "download": "Download uploaded files"
    },

    # ===== BRANCH MANAGEMENT =====
    "branch": {
        "create": "Create new branches",
        "read": "View branch information",
        "update": "Update branch information",
        "delete": "Delete branches",
        "manage": "Full branch management access",
        "view_all": "View all branches",
        "export": "Export branch data"
    },

    # ===== BACKUP MANAGEMENT =====
    "backup": {
        "create": "Create database backups",
        "read": "View backup information",
        "update": "Update backup metadata",
        "delete": "Delete backups",
        "manage": "Full backup management access",
        "view": "View backup list and statistics",
        "restore": "Restore from backups",
        "download": "Download backup files",
        "verify": "Verify backup integrity",
        "schedule": "Manage backup schedules",
        "retention": "Apply retention policies"
    },

    # ===== SYSTEM SETTINGS MANAGEMENT =====
    "system_settings": {
        "read": "View system settings",
        "update": "Update system settings",
        "manage": "Full system settings management access",
        "configure_currency": "Configure system currency",
        "configure_language": "Configure system language"
    },

    # ===== SYSTEM MONITORING =====
    "monitoring": {
        "read": "View system monitoring data",
        "manage": "Full monitoring management access",
        "view_metrics": "View system metrics",
        "view_logs": "View activity logs",
        "view_health": "View system health status",
        "export": "Export monitoring data"
    },

    # ===== SYSTEM ADMINISTRATION =====
    "system": {
        "admin": "Full system administration access",
        "manage": "Manage system settings",
        "view": "View system information",
        "view_permissions": "View system permissions",
        "manage_permissions": "Manage system permissions",
        "view_roles": "View system roles",
        "manage_roles": "Manage system roles",
        "view_audit": "View system audit logs",
        "export": "Export system data",
        "import": "Import system data"
    },

    # ===== RBAC MANAGEMENT =====
    "rbac": {
        "manage": "Full RBAC management access",
        "view": "View RBAC configuration",
        "create": "Create RBAC entities",
        "update": "Update RBAC entities",
        "delete": "Delete RBAC entities"
    }
}


# ============================================================================
# ROLE DEFINITIONS WITH PERMISSIONS
# ============================================================================

ROLE_DEFINITIONS = {
    # ===== SUPER ADMINISTRATOR =====
    "superadmin": {
        "display_name": "Super Administrator",
        "description": "Full system access with all permissions across all branches",
        "is_system": True,
        "priority": 1000,
        "branch_specific": False,
        "permissions": "ALL"  # Special marker for all permissions
    },

    # ===== SYSTEM ADMINISTRATOR =====
    "system_admin": {
        "display_name": "System Administrator",
        "description": "System-level administration and configuration access",
        "is_system": True,
        "priority": 900,
        "branch_specific": False,
        "permissions": [
            # System Management
            "system.admin", "system.manage", "system.view",
            "system.view_audit", "system.export", "system.import",

            # RBAC Management
            "rbac.manage", "rbac.view", "rbac.create", "rbac.update", "rbac.delete",

            # Branch Management
            "branch.create", "branch.read", "branch.update", "branch.delete", "branch.manage", "branch.view_all",

            # Backup Management
            "backup.create", "backup.read", "backup.manage", "backup.restore", "backup.schedule",

            # Monitoring
            "monitoring.read", "monitoring.manage", "monitoring.view_metrics", "monitoring.view_logs",

            # System Settings
            "system_settings.read", "system_settings.update", "system_settings.manage",

            # User Management
            "user.create", "user.read", "user.update", "user.delete", "user.manage", "user.view_all"
        ]
    },

    # ===== SCHOOL PRINCIPAL =====
    "principal": {
        "display_name": "School Principal",
        "description": "Full access to all school operations within branch",
        "is_system": False,
        "priority": 800,
        "branch_specific": True,
        "permissions": [
            # Student Management
            "student.create", "student.read", "student.update", "student.delete",
            "student.manage", "student.view_branch", "student.export", "student.approve",

            # Teacher Management
            "teacher.create", "teacher.read", "teacher.update", "teacher.delete",
            "teacher.manage", "teacher.view_branch", "teacher.assign_class", "teacher.assign_subject",

            # Parent Management
            "parent.create", "parent.read", "parent.update", "parent.view_branch",
            "parent.link_student", "parent.unlink_student",

            # Class Management
            "class.create", "class.read", "class.update", "class.delete", "class.manage", "class.view_branch",

            # Academic Management
            "subject.create", "subject.read", "subject.update", "subject.delete", "subject.manage", "subject.view_branch",
            "grade_level.create", "grade_level.read", "grade_level.update", "grade_level.manage", "grade_level.view_branch",
            "exam.create", "exam.read", "exam.update", "exam.delete", "exam.manage", "exam.view_branch", "exam.publish",
            "timetable.create", "timetable.read", "timetable.update", "timetable.manage", "timetable.view_branch",
            "calendar.create", "calendar.read", "calendar.update", "calendar.delete", "calendar.manage", "calendar.view_branch",

            # Financial Management
            "payment.read", "payment.view_branch", "payment.approve", "payment.generate",
            "fee.create", "fee.read", "fee.update", "fee.manage", "fee.view_branch",
            "receipt.read", "receipt.view_branch", "receipt.generate",

            # Operations
            "attendance.read", "attendance.view_branch", "attendance.generate",
            "discipline.read", "discipline.update", "discipline.approve", "discipline.view_branch",
            "inventory.read", "inventory.update", "inventory.approve", "inventory.view_branch",

            # Communications
            "notification.create", "notification.send", "notification.view_branch",
            "communication.create", "communication.send", "communication.view_branch",
            "announcement.create", "announcement.send", "announcement.approve", "announcement.view_branch",

            # Reports
            "report.create", "report.read", "report.generate", "report.view_branch", "report.export"
        ]
    },

    # ===== ACADEMIC COORDINATOR =====
    "academic_coordinator": {
        "display_name": "Academic Coordinator",
        "description": "Manages academic operations, curriculum, and assessments",
        "is_system": False,
        "priority": 700,
        "branch_specific": True,
        "permissions": [
            # Academic Management
            "subject.create", "subject.read", "subject.update", "subject.view_branch",
            "grade_level.read", "grade_level.update", "grade_level.view_branch",
            "exam.create", "exam.read", "exam.update", "exam.manage", "exam.view_branch", "exam.publish",
            "question_bank.create", "question_bank.read", "question_bank.update", "question_bank.manage",
            "timetable.create", "timetable.read", "timetable.update", "timetable.view_branch", "timetable.generate",
            "calendar.create", "calendar.read", "calendar.update", "calendar.view_branch",

            # Student & Teacher Info
            "student.read", "student.view_branch",
            "teacher.read", "teacher.view_branch", "teacher.assign_subject",
            "class.read", "class.update", "class.view_branch",

            # Grades
            "grade.read", "grade.update", "grade.approve", "grade.view_branch",

            # Reports
            "report.create", "report.read", "report.generate", "report.view_branch"
        ]
    },

    # ===== TEACHER =====
    "teacher": {
        "display_name": "Teacher",
        "description": "Classroom teacher with access to assigned classes and students",
        "is_system": False,
        "priority": 500,
        "branch_specific": True,
        "permissions": [
            # Student Management
            "student.read", "student.view_own",

            # Class Management
            "class.read", "class.view_own",

            # Academic
            "subject.read", "subject.view_branch",
            "exam.read", "exam.view_own", "exam.grade",
            "timetable.read", "timetable.view_own",
            "calendar.read", "calendar.view_branch",

            # Grades
            "grade.create", "grade.read", "grade.update", "grade.view_own",

            # Attendance
            "attendance.create", "attendance.read", "attendance.update", "attendance.view_own",

            # Discipline
            "discipline.create", "discipline.read", "discipline.view_own",
            "behavior.create", "behavior.read", "behavior.view_own",

            # Communication
            "notification.read", "notification.view_own",
            "communication.create", "communication.read",
            "message.create", "message.read", "message.send", "message.view_own",

            # Reports
            "report.read", "report.generate", "report.view_own"
        ]
    },

    # ===== ACCOUNTANT =====
    "accountant": {
        "display_name": "Accountant",
        "description": "Manages financial operations, fees, and payments",
        "is_system": False,
        "priority": 600,
        "branch_specific": True,
        "permissions": [
            # Payment Management
            "payment.create", "payment.read", "payment.update", "payment.view_branch",
            "payment.export", "payment.generate", "payment.generate_receipt", "payment.reconcile",

            # Fee Management
            "fee.create", "fee.read", "fee.update", "fee.view_branch", "fee.activate", "fee.deactivate",

            # Receipt Management
            "receipt.create", "receipt.read", "receipt.view_branch", "receipt.generate",
            "receipt.download", "receipt.resend", "receipt.bulk_generate",

            # Student Info (for billing)
            "student.read", "student.view_branch",
            "parent.read", "parent.view_branch",

            # Reports
            "report.read", "report.generate", "report.view_branch", "report.export",
            "report.view_daily_collection", "report.view_outstanding_fees",
            "report.view_payment_summary", "report.view_fee_analysis"
        ]
    },

    # ===== FRONT DESK / RECEPTIONIST =====
    "receptionist": {
        "display_name": "Receptionist",
        "description": "Handles front desk operations, inquiries, and basic data entry",
        "is_system": False,
        "priority": 400,
        "branch_specific": True,
        "permissions": [
            # Student & Parent Management
            "student.create", "student.read", "student.view_branch",
            "parent.create", "parent.read", "parent.view_branch", "parent.link_student",

            # Communication
            "notification.create", "notification.send", "notification.view_branch",
            "communication.create", "communication.send",
            "message.create", "message.send",

            # Basic Info
            "class.read", "class.view_branch",
            "teacher.read", "teacher.view_branch",
            "calendar.read", "calendar.view_branch",

            # Upload
            "upload.create", "upload.read"
        ]
    },

    # ===== PARENT =====
    "parent": {
        "display_name": "Parent/Guardian",
        "description": "Access to view own children's information and make payments",
        "is_system": False,
        "priority": 300,
        "branch_specific": False,
        "permissions": [
            # Student Info (Own Children)
            "student.read", "student.view_own",

            # Academic Info
            "grade.read", "grade.view_own",
            "exam.read", "exam.view_own",
            "attendance.read", "attendance.view_own",
            "timetable.read", "timetable.view_own",
            "calendar.read",

            # Discipline & Behavior
            "discipline.read", "discipline.view_own",
            "behavior.read", "behavior.view_own",

            # Financial
            "payment.create", "payment.read", "payment.view_own",
            "fee.read",
            "receipt.read", "receipt.view_own", "receipt.download",

            # Communication
            "notification.read", "notification.view_own", "notification.mark_read",
            "communication.read",
            "message.create", "message.read", "message.send", "message.view_own",
            "announcement.read",

            # Own Profile
            "parent.read", "parent.view_own", "parent.update",
            "user.view_own", "user.update"
        ]
    },

    # ===== STUDENT =====
    "student": {
        "display_name": "Student",
        "description": "Student access to view own academic information",
        "is_system": False,
        "priority": 200,
        "branch_specific": False,
        "permissions": [
            # Own Info
            "student.read", "student.view_own", "student.update",
            "user.view_own", "user.update",

            # Academic
            "grade.read", "grade.view_own",
            "exam.read", "exam.view_own", "exam.submit",
            "attendance.read", "attendance.view_own",
            "timetable.read", "timetable.view_own",
            "calendar.read",
            "class.read", "class.view_own",
            "subject.read",

            # Discipline
            "discipline.read", "discipline.view_own",
            "behavior.read", "behavior.view_own",

            # Communication
            "notification.read", "notification.view_own", "notification.mark_read",
            "communication.read",
            "message.read", "message.view_own",
            "announcement.read"
        ]
    },

    # ===== LIBRARIAN =====
    "librarian": {
        "display_name": "Librarian",
        "description": "Manages library inventory and resources",
        "is_system": False,
        "priority": 450,
        "branch_specific": True,
        "permissions": [
            # Inventory Management
            "inventory.create", "inventory.read", "inventory.update", "inventory.view_branch",

            # Student Info (for issuing books)
            "student.read", "student.view_branch",
            "teacher.read", "teacher.view_branch",

            # Reports
            "report.read", "report.generate"
        ]
    },

    # ===== TRANSPORT MANAGER =====
    "transport_manager": {
        "display_name": "Transport Manager",
        "description": "Manages school transport and routes",
        "is_system": False,
        "priority": 450,
        "branch_specific": True,
        "permissions": [
            # Transport Management
            "transport.create", "transport.read", "transport.update", "transport.delete",
            "transport.manage", "transport.view_branch", "transport.export",

            # Student Info
            "student.read", "student.view_branch",

            # Reports
            "report.read", "report.generate"
        ]
    },

    # ===== HR MANAGER =====
    "hr_manager": {
        "display_name": "HR Manager",
        "description": "Manages staff, teachers, and HR operations",
        "is_system": False,
        "priority": 650,
        "branch_specific": True,
        "permissions": [
            # Teacher Management
            "teacher.create", "teacher.read", "teacher.update", "teacher.delete",
            "teacher.view_branch", "teacher.export",

            # User Management
            "user.create", "user.read", "user.update", "user.view_branch",

            # Reports
            "report.read", "report.generate", "report.export"
        ]
    },

    # ===== DATA ANALYST =====
    "data_analyst": {
        "display_name": "Data Analyst",
        "description": "Access to reports and analytics across the system",
        "is_system": False,
        "priority": 550,
        "branch_specific": True,
        "permissions": [
            # View Access
            "student.read", "student.view_branch",
            "teacher.read", "teacher.view_branch",
            "class.read", "class.view_branch",
            "attendance.read", "attendance.view_branch",
            "grade.read", "grade.view_branch",
            "exam.read", "exam.view_branch",
            "payment.read", "payment.view_branch",
            "fee.read", "fee.view_branch",

            # Reports
            "report.create", "report.read", "report.generate", "report.view_all",
            "report.export", "report.view_daily_collection", "report.view_outstanding_fees",
            "report.view_payment_summary", "report.view_fee_analysis",

            # Monitoring
            "monitoring.read", "monitoring.view_metrics"
        ]
    }
}


# ============================================================================
# POPULATION FUNCTIONS
# ============================================================================

async def populate_permissions(db):
    """Populate all permissions in the RBAC system."""
    print("\n" + "="*70)
    print("📋 POPULATING PERMISSIONS")
    print("="*70)

    permissions_collection = db.permissions
    created_count = 0
    updated_count = 0
    skipped_count = 0

    # Iterate through all resource-action combinations
    for resource, actions in PERMISSION_DEFINITIONS.items():
        for action, description in actions.items():
            permission_name = f"{resource}.{action}"

            # Check if permission already exists
            existing = await permissions_collection.find_one({"name": permission_name})

            if existing:
                # Update description if different
                if existing.get("description") != description:
                    await permissions_collection.update_one(
                        {"name": permission_name},
                        {
                            "$set": {
                                "description": description,
                                "updated_at": datetime.utcnow()
                            }
                        }
                    )
                    print(f"  📝 Updated: {permission_name}")
                    updated_count += 1
                else:
                    skipped_count += 1
            else:
                # Create new permission
                permission = {
                    "name": permission_name,
                    "resource": resource,
                    "action": action,
                    "description": description,
                    "is_active": True,
                    "created_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow()
                }
                await permissions_collection.insert_one(permission)
                print(f"  ✅ Created: {permission_name}")
                created_count += 1

    print(f"\n📊 Permission Summary:")
    print(f"   ✅ Created: {created_count}")
    print(f"   📝 Updated: {updated_count}")
    print(f"   ⏭️  Skipped: {skipped_count}")
    print(f"   📦 Total: {created_count + updated_count + skipped_count}")

    total_in_db = await permissions_collection.count_documents({})
    print(f"   💾 Database Total: {total_in_db}")

    return created_count, updated_count, skipped_count


async def populate_roles(db):
    """Populate all roles with their permissions."""
    print("\n" + "="*70)
    print("👥 POPULATING ROLES")
    print("="*70)

    roles_collection = db.roles
    permissions_collection = db.permissions
    created_count = 0
    updated_count = 0
    skipped_count = 0

    # Get all permissions for "ALL" marker
    all_permissions = await permissions_collection.find({"is_active": True}).to_list(None)
    all_permission_names = [p["name"] for p in all_permissions]

    for role_name, role_data in ROLE_DEFINITIONS.items():
        # Check if role already exists
        existing = await roles_collection.find_one({"name": role_name})

        # Determine permissions
        if role_data["permissions"] == "ALL":
            permissions = all_permission_names
        else:
            permissions = role_data["permissions"]

        role_doc = {
            "name": role_name,
            "display_name": role_data["display_name"],
            "description": role_data["description"],
            "permissions": permissions,
            "is_system": role_data["is_system"],
            "is_active": True,
            "priority": role_data["priority"],
            "branch_specific": role_data["branch_specific"],
            "updated_at": datetime.utcnow()
        }

        if existing:
            # Update role
            await roles_collection.update_one(
                {"name": role_name},
                {"$set": role_doc}
            )
            print(f"  📝 Updated: {role_name} ({role_data['display_name']}) - {len(permissions)} permissions")
            updated_count += 1
        else:
            # Create new role
            role_doc["created_at"] = datetime.utcnow()
            await roles_collection.insert_one(role_doc)
            print(f"  ✅ Created: {role_name} ({role_data['display_name']}) - {len(permissions)} permissions")
            created_count += 1

    print(f"\n📊 Role Summary:")
    print(f"   ✅ Created: {created_count}")
    print(f"   📝 Updated: {updated_count}")
    print(f"   📦 Total: {created_count + updated_count}")

    total_in_db = await roles_collection.count_documents({})
    print(f"   💾 Database Total: {total_in_db}")

    return created_count, updated_count


async def create_indexes(db):
    """Create database indexes for performance."""
    print("\n" + "="*70)
    print("⚡ CREATING DATABASE INDEXES")
    print("="*70)

    # Permissions indexes
    await db.permissions.create_index("name", unique=True)
    await db.permissions.create_index([("resource", 1), ("action", 1)])
    print("  ✅ Created permissions indexes")

    # Roles indexes
    await db.roles.create_index("name", unique=True)
    await db.roles.create_index("priority")
    print("  ✅ Created roles indexes")

    # User roles indexes
    await db.user_roles.create_index([("user_id", 1), ("role_id", 1)])
    await db.user_roles.create_index("user_id")
    await db.user_roles.create_index("role_id")
    print("  ✅ Created user_roles indexes")

    print("  🎉 All indexes created successfully")


async def print_summary(db):
    """Print final summary of the RBAC system."""
    print("\n" + "="*70)
    print("📊 FINAL RBAC SYSTEM SUMMARY")
    print("="*70)

    # Count resources
    resources = set()
    async for perm in db.permissions.find():
        resources.add(perm["resource"])

    print(f"\n🔹 Resources: {len(resources)}")
    for resource in sorted(resources):
        count = await db.permissions.count_documents({"resource": resource})
        print(f"   • {resource}: {count} permissions")

    # Count roles
    total_roles = await db.roles.count_documents({})
    system_roles = await db.roles.count_documents({"is_system": True})
    branch_roles = await db.roles.count_documents({"branch_specific": True})

    print(f"\n🔹 Roles: {total_roles}")
    print(f"   • System Roles: {system_roles}")
    print(f"   • Branch-Specific Roles: {branch_roles}")

    # List all roles
    print(f"\n🔹 Role Details:")
    async for role in db.roles.find().sort("priority", -1):
        perm_count = len(role.get("permissions", []))
        role_type = "System" if role.get("is_system") else "Branch" if role.get("branch_specific") else "Global"
        priority = role.get("priority", 0)
        print(f"   • {role['display_name']:30} [{role_type:8}] Priority: {priority:4} | {perm_count:3} permissions")

    total_permissions = await db.permissions.count_documents({})
    print(f"\n🔹 Total Permissions: {total_permissions}")

    print("\n" + "="*70)
    print("✨ RBAC POPULATION COMPLETED SUCCESSFULLY!")
    print("="*70)


# ============================================================================
# MAIN EXECUTION
# ============================================================================

async def main():
    """Main execution function."""
    print("\n")
    print("="*70)
    print("🚀 COMPREHENSIVE RBAC POPULATION FOR SCHOOL MANAGEMENT SYSTEM")
    print("="*70)
    print(f"📅 Started at: {datetime.utcnow().isoformat()}")

    # Connect to MongoDB
    client = AsyncIOMotorClient(MONGODB_URI)
    db = client[DATABASE_NAME]

    try:
        # Step 1: Populate Permissions
        await populate_permissions(db)

        # Step 2: Populate Roles
        await populate_roles(db)

        # Step 3: Create Indexes
        await create_indexes(db)

        # Step 4: Print Summary
        await print_summary(db)

        print(f"\n📅 Completed at: {datetime.utcnow().isoformat()}")
        return True

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        client.close()


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
