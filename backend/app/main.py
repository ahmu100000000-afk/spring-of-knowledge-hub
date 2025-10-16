from fastapi import FastAPI, WebSocket, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from starlette.middleware.sessions import SessionMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
import os
from dotenv import load_dotenv
import asyncio
import logging

load_dotenv()

# Choose database implementation based on environment
USE_MOCK_DB = os.getenv("USE_MOCK_DB", "false").lower() == "true"

if USE_MOCK_DB:
    print("🔧 Using mock database for development")
    from .db_mock import get_db
else:
    print("🗄️ Using MongoDB database")
    from .db import get_db

from .routers import users, branches, students, teachers, attendance, backups, classes, grade_levels, grade_transitions, student_enrollments, subjects, stats, uploads, exams, exam_results, academic_calendar, communication, discipline, reports, notifications, inventory, parents, timetable, enhanced_calendar, permissions, fee_categories, system_monitoring, system_admin, rbac, auth, admin_users, student_auth
from .routers import teachers_enhanced, grade_levels_branch_aware, websocket_notifications, system_settings, student_password_reset, student_accounts

# Grade-level bulk import routes
try:
    from .routers import grade_level_bulk_import
    GRADE_LEVEL_BULK_IMPORT_AVAILABLE = True
    print("✅ Grade-level bulk import routes enabled")
except ImportError as e:
    print(f"⚠️  Grade-level bulk import routes disabled: {e}")
    GRADE_LEVEL_BULK_IMPORT_AVAILABLE = False

# Student bulk import routes
try:
    from .routers import student_bulk_import
    STUDENT_BULK_IMPORT_AVAILABLE = True
    print("✅ Student bulk import routes enabled")
except ImportError as e:
    print(f"⚠️  Student bulk import routes disabled: {e}")
    STUDENT_BULK_IMPORT_AVAILABLE = False

# Payment routes - re-enabled after fixing import issues
try:
    from .routers import payments
    PAYMENTS_AVAILABLE = True
    print("✅ Payment routes enabled")
except ImportError as e:
    print(f"⚠️  Payment routes disabled: {e}")
    PAYMENTS_AVAILABLE = False

# Payment receipts routes
try:
    from .routers import payment_receipts
    PAYMENT_RECEIPTS_AVAILABLE = True
    print("✅ Payment receipts routes enabled")
except ImportError as e:
    print(f"⚠️  Payment receipts routes disabled: {e}")
    PAYMENT_RECEIPTS_AVAILABLE = False

# Payment reports routes
try:
    from .routers import payment_reports
    PAYMENT_REPORTS_AVAILABLE = True
    print("✅ Payment reports routes enabled")
except ImportError as e:
    print(f"⚠️  Payment reports routes disabled: {e}")
    PAYMENT_REPORTS_AVAILABLE = False

# Payment bulk import routes - temporarily disabled due to Git merge conflicts in bulk_import_handler
# try:
#     from .routers import payment_bulk_import
#     PAYMENT_BULK_IMPORT_AVAILABLE = True
#     print("✅ Payment bulk import routes enabled")
# except ImportError as e:
#     print(f"⚠️  Payment bulk import routes disabled: {e}")
PAYMENT_BULK_IMPORT_AVAILABLE = False
print("⚠️  Payment bulk import routes disabled: Git merge conflicts in bulk_import_handler.py")

from .utils.rate_limit import rate_limiter, periodic_cleanup

app = FastAPI(
    title="Spring of Knowledge Hub API",
    version="1.0.0",
    docs_url="/docs" if os.getenv("ENVIRONMENT", "development") == "development" else None,
    redoc_url="/redoc" if os.getenv("ENVIRONMENT", "development") == "development" else None,
    redirect_slashes=True  # Enable automatic trailing slash redirects for better compatibility
)

# Configure logging
logger = logging.getLogger("app")
IS_PRODUCTION = os.getenv("ENVIRONMENT", "development") == "production"

# Global exception handlers for production security
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle HTTP exceptions with generic messages in production"""
    if IS_PRODUCTION and exc.status_code == 500:
        # Log the actual error for debugging
        logger.error(f"Internal server error: {exc.detail}", exc_info=True)
        # Return generic message to user
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error. Please contact support."}
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors without exposing internal details"""
    if IS_PRODUCTION:
        # Log the actual validation errors
        logger.warning(f"Validation error: {exc.errors()}")
        # Return generic message
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "Invalid request data. Please check your input."}
        )
    # In development, show detailed errors
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()}
    )

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """Catch-all exception handler for production security"""
    # Always log the actual error
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)

    if IS_PRODUCTION:
        # Return generic message in production
        return JSONResponse(
            status_code=500,
            content={"detail": "An error occurred. Please contact support."}
        )
    # In development, show the actual error
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc), "type": type(exc).__name__}
    )

# Security middleware - Trusted Host (re-enabled with WebSocket support)
if IS_PRODUCTION:
    # In production, use strict host validation
    allowed_hosts_str = os.getenv("ALLOWED_HOSTS", "")
    if allowed_hosts_str:
        allowed_hosts = [host.strip() for host in allowed_hosts_str.split(",")]
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=allowed_hosts
        )
        logger.info(f"TrustedHostMiddleware enabled with hosts: {allowed_hosts}")
    else:
        logger.warning("ALLOWED_HOSTS not set in production!")
else:
    # In development, allow localhost and common development hosts
    allowed_hosts = ["localhost", "127.0.0.1", "*.local", "*.localhost"]
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=allowed_hosts
    )

# Compression middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Security headers middleware
@app.middleware("http")
async def add_security_headers(request, call_next):
    """Add security headers to all responses"""
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response

# Session middleware for CSRF protection - disabled for WebSocket support
# WebSockets don't work well with session middleware
# session_secret = os.getenv("SESSION_SECRET_KEY")
# if not session_secret:
#     session_secret = os.urandom(32).hex()
#     print("⚠️  SESSION_SECRET_KEY not set, using generated key")

# app.add_middleware(
#     SessionMiddleware,
#     secret_key=session_secret
# )

# CORS configuration with environment-based strictness
if IS_PRODUCTION:
    # Production: Use specific origins from environment (should be single origin)
    origins_str = os.getenv("CORS_ORIGINS", "")
    if not origins_str:
        logger.warning("CORS_ORIGINS not set in production! Defaulting to empty list.")
        origins = []
    else:
        origins = [origin.strip() for origin in origins_str.split(",")]
        logger.info(f"Production CORS origins: {origins}")
else:
    # Development: Allow multiple localhost ports for testing
    origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:8080,http://localhost:8081,http://localhost:8082,http://localhost:8083,http://localhost:8084,http://localhost:8085,http://localhost:8086,http://localhost:5173,http://127.0.0.1:3000,http://127.0.0.1:8080,http://127.0.0.1:8081,http://127.0.0.1:8082,http://127.0.0.1:8083,http://127.0.0.1:8084,http://127.0.0.1:8085,http://127.0.0.1:8086,http://127.0.0.1:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With", "Accept", "Origin", "X-CSRF-Token"],
    expose_headers=["X-Total-Count", "X-Page", "X-Per-Page"],
)

# Mount static files for uploads
# SECURITY: Disabled - uploads are served through authenticated /uploads router instead
# This prevents unauthorized access to uploaded files which may contain PII
# app.mount("/uploads", StaticFiles(directory="public/lovable-uploads"), name="uploads")

app.include_router(users.router, prefix="/users", tags=["users"])
app.include_router(branches.router, prefix="/branches", tags=["branches"])
app.include_router(students.router, prefix="/students", tags=["students"])
app.include_router(teachers.router, prefix="/teachers", tags=["teachers"])
app.include_router(teachers_enhanced.router, prefix="/teachers/enhanced", tags=["teachers"])
app.include_router(attendance.router, prefix="/attendance", tags=["attendance"])
app.include_router(backups.router, prefix="/backups", tags=["backups"])
app.include_router(classes.router, prefix="/classes", tags=["classes"])
app.include_router(grade_levels.router, prefix="/grade-levels", tags=["grade-levels"])
app.include_router(grade_levels_branch_aware.router, prefix="/grade-levels-branch", tags=["grade-levels-branch"])
app.include_router(grade_transitions.router, prefix="/grade-transitions", tags=["grade-transitions"])
app.include_router(student_enrollments.router, prefix="/student-enrollments", tags=["student-enrollments"])
app.include_router(subjects.router, prefix="/subjects", tags=["subjects"])
app.include_router(stats.router, prefix="/stats", tags=["statistics"])
app.include_router(uploads.router, prefix="/uploads", tags=["uploads"])
app.include_router(exams.router, prefix="/exams", tags=["exams"])
app.include_router(exam_results.router, prefix="/exam-results", tags=["exam-results"])
app.include_router(academic_calendar.router, prefix="/academic-calendar", tags=["academic-calendar"])
app.include_router(communication.router, prefix="/communication", tags=["communication"])
app.include_router(discipline.router, prefix="/discipline", tags=["discipline"])
app.include_router(reports.router, prefix="/reports", tags=["reports"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["notifications"])
app.include_router(inventory.router, prefix="/inventory", tags=["inventory"])
app.include_router(parents.router, prefix="/parents", tags=["parents"])
app.include_router(timetable.router, prefix="/api/timetable", tags=["timetable"])
app.include_router(enhanced_calendar.router, tags=["enhanced-calendar"])
app.include_router(permissions.router, prefix="/permissions", tags=["permissions"])
app.include_router(fee_categories.router, prefix="/fee-categories", tags=["fee-categories"])
app.include_router(system_monitoring.router, prefix="/system-monitoring", tags=["system-monitoring"])
app.include_router(system_admin.router, prefix="/system-admin", tags=["system-admin"])
app.include_router(system_settings.router, prefix="/system-settings", tags=["system-settings"])
app.include_router(rbac.router, prefix="/rbac", tags=["rbac"])
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(student_auth.router, tags=["student-auth"])
app.include_router(student_password_reset.router, tags=["student-password-reset"])
app.include_router(student_accounts.router, prefix="/accounts", tags=["student-accounts"])
app.include_router(admin_users.router, prefix="/admin-users", tags=["admin-users"])
app.include_router(websocket_notifications.router, prefix="/api", tags=["websocket-notifications"])

# Payment Management Routes
if PAYMENTS_AVAILABLE:
    app.include_router(payments.router, prefix="/payments", tags=["payments"])
    print("✅ Payment routes enabled")
else:
    print("❌ Payment routes disabled")

if PAYMENT_RECEIPTS_AVAILABLE:
    app.include_router(payment_receipts.router, prefix="/payment-receipts", tags=["payment-receipts"])
    print("✅ Payment receipts routes enabled")
else:
    print("❌ Payment receipts routes disabled")

if PAYMENT_REPORTS_AVAILABLE:
    app.include_router(payment_reports.router, prefix="/payment-reports", tags=["payment-reports"])
    print("✅ Payment reports routes enabled")
else:
    print("❌ Payment reports routes disabled")

if PAYMENT_BULK_IMPORT_AVAILABLE:
    app.include_router(payment_bulk_import.router, prefix="/payment-bulk-import", tags=["payment-bulk-import"])
    print("✅ Payment bulk import routes enabled")
else:
    print("❌ Payment bulk import routes disabled")

if GRADE_LEVEL_BULK_IMPORT_AVAILABLE:
    app.include_router(grade_level_bulk_import.router, prefix="/grade-level-bulk-import", tags=["grade-level-bulk-import"])
    print("✅ Grade-level bulk import routes enabled")
else:
    print("❌ Grade-level bulk import routes disabled")

if STUDENT_BULK_IMPORT_AVAILABLE:
    app.include_router(student_bulk_import.router, prefix="/students", tags=["student-bulk-import"])
    print("✅ Student bulk import routes enabled")
else:
    print("❌ Student bulk import routes disabled")


# WebSocket endpoint
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time communication"""
    print(f"🔌 WebSocket connection attempt from {websocket.client}")
    try:
        if not USE_MOCK_DB:
            from .utils.websocket_manager import get_websocket_manager
            from .db import db
            print("📡 Initializing WebSocket manager...")
            manager = get_websocket_manager(db)
            print("✅ WebSocket manager ready, connecting client...")
            await manager.connect_client(websocket)
        else:
            print("❌ WebSocket not available in mock mode")
            await websocket.close(code=1011, reason="WebSocket not available in mock mode")
    except Exception as e:
        print(f"❌ WebSocket connection error: {e}")
        import traceback
        traceback.print_exc()
        raise

@app.on_event("startup")
async def startup_event():
    """Run startup tasks."""
    # Start periodic cleanup task
    asyncio.create_task(periodic_cleanup())

    # Initialize data synchronization system
    if not USE_MOCK_DB:
        # ALWAYS start WebSocket manager first, even if sync system fails
        try:
            from .utils.websocket_manager import get_websocket_manager
            from .db import db

            websocket_manager = get_websocket_manager(db)
            await websocket_manager.start()
            print("✅ WebSocket manager started")
        except Exception as e:
            print(f"⚠️  Warning: Could not start WebSocket manager: {e}")

        # Then try to initialize sync system and connect it to WebSocket manager
        try:
            from .utils.data_sync import initialize_sync_system
            from .services.notification_service import NotificationService
            from .services.realtime_notification_broadcaster import get_notification_broadcaster
            from .services.change_detection_agent import get_change_detection_agent
            from .db import client, db

            sync_manager = await initialize_sync_system(client, db.name)

            # Connect WebSocket manager to sync system
            websocket_manager = get_websocket_manager(db)
            websocket_manager.connect_to_sync_manager(sync_manager)

            # Initialize notification system
            notification_service = NotificationService(db)
            broadcaster = get_notification_broadcaster(db)
            broadcaster.set_websocket_manager(websocket_manager)

            # Initialize change detection agent
            change_agent = get_change_detection_agent(db, notification_service, broadcaster)
            await change_agent.start()

            # Connect change agent to sync manager
            for collection in ["grades", "exam_results", "attendance", "payments", "exams",
                             "assignments", "students", "classes", "announcements", "messages",
                             "incidents", "disciplinary_actions"]:
                for event_type in ["insert", "update", "delete"]:
                    event_key = f"{collection}:{event_type}"
                    sync_manager.add_event_handler(event_key, change_agent.handle_change_event)

            print("✅ Data synchronization system started")
            print("✅ Notification system initialized")
            print("✅ Change detection agent started")
        except Exception as e:
            print(f"⚠️  Warning: Could not start sync system: {e}")
            print("⚠️  WebSocket manager will work without sync system integration")

        # Start automatic backup scheduler
        try:
            from .services.advanced_backup_scheduler import get_advanced_backup_scheduler
            from .db import db

            scheduler = get_advanced_backup_scheduler(db, backup_dir="./backups")
            await scheduler.start()
            print("✅ Automatic backup scheduler started")
        except Exception as e:
            print(f"⚠️  Warning: Could not start backup scheduler: {e}")

        # Start notification scheduler
        try:
            from .services.notification_scheduler import get_notification_scheduler
            from .db import db

            notification_scheduler = get_notification_scheduler(db)
            await notification_scheduler.start()
            print("✅ Notification scheduler started")
        except Exception as e:
            print(f"⚠️  Warning: Could not start notification scheduler: {e}")

    print("✅ API server started successfully")

@app.on_event("shutdown")
async def shutdown_event():
    """Run shutdown tasks."""
    if not USE_MOCK_DB:
        try:
            from .utils.data_sync import shutdown_sync_system
            from .utils.websocket_manager import get_websocket_manager
            from .services.change_detection_agent import get_change_detection_agent
            from .db import db

            # Stop change detection agent
            change_agent = get_change_detection_agent(db)
            await change_agent.stop()

            # Stop WebSocket manager
            websocket_manager = get_websocket_manager(db)
            await websocket_manager.stop()

            # Shutdown sync system
            await shutdown_sync_system()

            print("✅ Change detection agent stopped")
            print("✅ Data synchronization system stopped")
            print("✅ WebSocket manager stopped")
        except Exception as e:
            print(f"⚠️  Warning: Error during shutdown: {e}")

        # Stop automatic backup scheduler
        try:
            from .services.advanced_backup_scheduler import get_advanced_backup_scheduler

            scheduler = get_advanced_backup_scheduler()
            await scheduler.stop()
            print("✅ Automatic backup scheduler stopped")
        except Exception as e:
            print(f"⚠️  Warning: Error stopping backup scheduler: {e}")

        # Stop notification scheduler
        try:
            from .services.notification_scheduler import get_notification_scheduler

            notification_scheduler = get_notification_scheduler()
            await notification_scheduler.stop()
            print("✅ Notification scheduler stopped")
        except Exception as e:
            print(f"⚠️  Warning: Error stopping notification scheduler: {e}")

    print("✅ API server stopped")

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "Spring of Knowledge Hub API"}
