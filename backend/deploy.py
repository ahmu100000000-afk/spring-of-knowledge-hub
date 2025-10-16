#!/usr/bin/env python3
"""
Automated Deployment Script for Spring of Knowledge Backend
============================================================

This script automates the complete deployment process:
1. Checks system requirements
2. Sets up Python virtual environment
3. Installs dependencies
4. Configures environment variables
5. Populates permissions and roles
6. Creates superadmin account
7. Verifies deployment

Usage:
    python3 deploy.py
    python3 deploy.py --admin-email admin@school.com --admin-password SecurePass123
"""

import sys
import os
import subprocess
import asyncio
import argparse
from pathlib import Path
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from passlib.context import CryptContext
import json

# Color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def print_header(message):
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{message:^70}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*70}{Colors.ENDC}\n")

def print_success(message):
    print(f"{Colors.OKGREEN}✓ {message}{Colors.ENDC}")

def print_error(message):
    print(f"{Colors.FAIL}✗ {message}{Colors.ENDC}")

def print_warning(message):
    print(f"{Colors.WARNING}⚠ {message}{Colors.ENDC}")

def print_info(message):
    print(f"{Colors.OKCYAN}ℹ {message}{Colors.ENDC}")

def run_command(command, description, shell=False):
    """Run a shell command and handle errors."""
    print_info(f"{description}...")
    try:
        if shell:
            result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        else:
            result = subprocess.run(command, check=True, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout)
        print_success(f"{description} completed")
        return True
    except subprocess.CalledProcessError as e:
        print_error(f"{description} failed: {e}")
        if e.stderr:
            print(e.stderr)
        return False

def check_python_version():
    """Check if Python 3.8+ is installed."""
    print_header("CHECKING SYSTEM REQUIREMENTS")
    version = sys.version_info
    print_info(f"Python version: {version.major}.{version.minor}.{version.micro}")

    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print_error("Python 3.8 or higher is required")
        return False

    print_success("Python version is compatible")
    return True

def check_mongodb():
    """Check if MongoDB is accessible."""
    print_info("Checking MongoDB connection...")
    load_dotenv()
    mongodb_uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")

    try:
        client = AsyncIOMotorClient(mongodb_uri, serverSelectionTimeoutMS=5000)
        # Synchronous check
        import pymongo
        sync_client = pymongo.MongoClient(mongodb_uri, serverSelectionTimeoutMS=5000)
        sync_client.admin.command('ping')
        print_success("MongoDB is accessible")
        return True
    except Exception as e:
        print_error(f"MongoDB connection failed: {e}")
        print_warning("Please ensure MongoDB is running and the MONGODB_URI is correct")
        return False

def setup_environment():
    """Set up environment file if it doesn't exist."""
    print_header("SETTING UP ENVIRONMENT")

    env_file = Path(".env")
    env_example = Path(".env.example")

    if env_file.exists():
        print_success(".env file already exists")
        return True

    if env_example.exists():
        print_info("Creating .env from .env.example...")
        with open(env_example, 'r') as f:
            content = f.read()
        with open(env_file, 'w') as f:
            f.write(content)
        print_success(".env file created from .env.example")
        print_warning("Please update .env with your actual configuration values")
        return True
    else:
        print_warning(".env.example not found, creating basic .env...")
        default_env = """# MongoDB Configuration
MONGODB_URI=mongodb://localhost:27017
DATABASE_NAME=spring_of_knowledge

# Security
SECRET_KEY=your-secret-key-change-this-in-production
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# CORS
CORS_ORIGINS=["http://localhost:3000","http://localhost:8080"]

# File Upload
MAX_UPLOAD_SIZE=10485760
UPLOAD_DIR=uploads

# Email (optional)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password
"""
        with open(env_file, 'w') as f:
            f.write(default_env)
        print_success(".env file created with default values")
        print_warning("IMPORTANT: Please update .env with your actual configuration values")
        return True

def setup_virtual_environment():
    """Create and activate virtual environment."""
    print_header("SETTING UP VIRTUAL ENVIRONMENT")

    venv_path = Path("venv")

    if venv_path.exists():
        print_success("Virtual environment already exists")
        return True

    if not run_command([sys.executable, "-m", "venv", "venv"], "Creating virtual environment"):
        return False

    print_success("Virtual environment created at ./venv")
    print_info("To activate: source venv/bin/activate (Linux/Mac) or venv\\Scripts\\activate (Windows)")
    return True

def install_dependencies():
    """Install Python dependencies."""
    print_header("INSTALLING DEPENDENCIES")

    # Determine pip path
    if sys.platform == "win32":
        pip_path = Path("venv/Scripts/pip")
    else:
        pip_path = Path("venv/bin/pip")

    if not pip_path.exists():
        print_warning("Virtual environment not found, using system pip")
        pip_cmd = "pip3"
    else:
        pip_cmd = str(pip_path)

    # Upgrade pip
    if not run_command([pip_cmd, "install", "--upgrade", "pip"], "Upgrading pip"):
        return False

    # Install requirements
    if not run_command([pip_cmd, "install", "-r", "requirements.txt"], "Installing requirements"):
        return False

    print_success("All dependencies installed")
    return True

async def populate_rbac_system(db):
    """Populate permissions and roles."""
    print_header("POPULATING RBAC SYSTEM")

    # Import the populate script
    sys.path.insert(0, str(Path(__file__).parent))
    from populate_complete_rbac import (
        populate_permissions,
        populate_roles
    )

    print_info("Populating permissions...")
    created, updated, skipped = await populate_permissions(db)
    print_success(f"Permissions - Created: {created}, Updated: {updated}, Skipped: {skipped}")

    print_info("Populating roles...")
    created, updated = await populate_roles(db)
    print_success(f"Roles - Created: {created}, Updated: {updated}")

    return True

async def create_superadmin(db, email, password):
    """Create superadmin account."""
    print_header("CREATING SUPERADMIN ACCOUNT")

    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    users_collection = db.users
    roles_collection = db.roles

    # Check if superadmin already exists
    existing_user = await users_collection.find_one({"email": email})
    if existing_user:
        print_warning(f"User with email {email} already exists")
        response = input("Do you want to update this user to superadmin? (y/n): ")
        if response.lower() != 'y':
            print_info("Skipping superadmin creation")
            return True

        # Update existing user
        await users_collection.update_one(
            {"email": email},
            {"$set": {
                "role": "superadmin",
                "is_active": True,
                "updated_at": datetime.utcnow()
            }}
        )
        print_success(f"Updated {email} to superadmin role")
    else:
        # Get superadmin role
        superadmin_role = await roles_collection.find_one({"name": "superadmin"})
        if not superadmin_role:
            print_error("Superadmin role not found. Please populate RBAC first.")
            return False

        # Create new superadmin user
        hashed_password = pwd_context.hash(password)
        user_doc = {
            "email": email,
            "password_hash": hashed_password,
            "full_name": "Super Administrator",
            "role": "superadmin",
            "is_active": True,
            "is_verified": True,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }

        result = await users_collection.insert_one(user_doc)
        print_success(f"Created superadmin account: {email}")
        print_info(f"User ID: {result.inserted_id}")

    print_info(f"\nSuperadmin Credentials:")
    print_info(f"Email: {email}")
    print_info(f"Password: {password}")
    print_warning("Please change this password after first login!")

    return True

async def verify_deployment(db):
    """Verify that deployment was successful."""
    print_header("VERIFYING DEPLOYMENT")

    # Check permissions
    permissions_count = await db.permissions.count_documents({"is_active": True})
    print_info(f"Active permissions: {permissions_count}")
    if permissions_count == 0:
        print_error("No permissions found")
        return False
    print_success("Permissions verified")

    # Check roles
    roles_count = await db.roles.count_documents({"is_active": True})
    print_info(f"Active roles: {roles_count}")
    if roles_count == 0:
        print_error("No roles found")
        return False
    print_success("Roles verified")

    # Check superadmin
    superadmin_count = await db.users.count_documents({"role": "superadmin"})
    print_info(f"Superadmin accounts: {superadmin_count}")
    if superadmin_count == 0:
        print_error("No superadmin accounts found")
        return False
    print_success("Superadmin account verified")

    print_success("Deployment verification completed successfully!")
    return True

async def async_main(args):
    """Main async deployment function."""
    load_dotenv()

    mongodb_uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    database_name = os.getenv("DATABASE_NAME", "spring_of_knowledge")

    client = AsyncIOMotorClient(mongodb_uri)
    db = client[database_name]

    try:
        # Populate RBAC
        if not await populate_rbac_system(db):
            return False

        # Create superadmin
        if not await create_superadmin(db, args.admin_email, args.admin_password):
            return False

        # Verify deployment
        if not await verify_deployment(db):
            return False

        return True

    finally:
        client.close()

def main():
    """Main deployment function."""
    parser = argparse.ArgumentParser(description="Deploy Spring of Knowledge Backend")
    parser.add_argument("--admin-email", default="superadmin@springofknowledge.edu",
                       help="Superadmin email address")
    parser.add_argument("--admin-password", default="Admin@123456",
                       help="Superadmin password")
    parser.add_argument("--skip-venv", action="store_true",
                       help="Skip virtual environment setup")
    parser.add_argument("--skip-deps", action="store_true",
                       help="Skip dependency installation")

    args = parser.parse_args()

    print_header("SPRING OF KNOWLEDGE BACKEND DEPLOYMENT")
    print_info(f"Deployment started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Step 1: Check Python version
    if not check_python_version():
        sys.exit(1)

    # Step 2: Set up environment
    if not setup_environment():
        sys.exit(1)

    # Step 3: Check MongoDB
    if not check_mongodb():
        print_error("MongoDB check failed. Please ensure MongoDB is running.")
        sys.exit(1)

    # Step 4: Set up virtual environment
    if not args.skip_venv:
        if not setup_virtual_environment():
            print_warning("Virtual environment setup failed, continuing anyway...")

    # Step 5: Install dependencies
    if not args.skip_deps:
        if not install_dependencies():
            print_error("Dependency installation failed")
            sys.exit(1)

    # Step 6 & 7: Populate RBAC and create superadmin (async)
    try:
        success = asyncio.run(async_main(args))
        if not success:
            print_error("Deployment failed")
            sys.exit(1)
    except Exception as e:
        print_error(f"Deployment error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # Success!
    print_header("DEPLOYMENT COMPLETED SUCCESSFULLY")
    print_success("Backend deployment completed!")
    print_info("\nNext steps:")
    print_info("1. Review and update .env file with production values")
    print_info("2. Start the backend server:")
    print_info("   uvicorn app.main:app --host 0.0.0.0 --port 8000")
    print_info("3. Login with superadmin credentials and change password")
    print_info("4. Set up systemd service for production (see DEPLOYMENT_GUIDE.md)")

    return 0

if __name__ == "__main__":
    sys.exit(main())
