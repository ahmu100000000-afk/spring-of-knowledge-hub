from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Request
from fastapi.responses import FileResponse
import os
import shutil
from pathlib import Path
from typing import List
from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from ..utils.input_validation import FileUploadValidator, InputValidator
from ..utils.rate_limit import rate_limiter
from ..models.user import User

router = APIRouter()

# Create uploads directory if it doesn't exist
UPLOAD_DIR = Path("public/lovable-uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Maximum file size: 10MB
MAX_FILE_SIZE = 10 * 1024 * 1024

@router.post("/upload")
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user_permissions)
):
    """
    Upload a file to the server with security validation and rate limiting
    """
    try:
        # Rate limiting: 10 uploads per hour per IP
        client_ip = request.client.host if request.client else "unknown"
        await rate_limiter.check_rate_limit(
            client_ip,
            max_requests=10,
            window_seconds=3600,
            endpoint="/uploads/upload"
        )
        # Read file content to get size
        file_content = await file.read()
        file_size = len(file_content)
        await file.seek(0)  # Reset file pointer

        # Validate file upload
        is_valid, validation_message = FileUploadValidator.validate_file_upload(
            filename=file.filename,
            content_type=file.content_type,
            file_size=file_size,
            max_size=MAX_FILE_SIZE
        )

        if not is_valid:
            raise HTTPException(status_code=400, detail=validation_message)

        # Sanitize filename to prevent path traversal
        sanitized_name = InputValidator.sanitize_filename(file.filename)
        file_extension = Path(sanitized_name).suffix

        # Create a unique filename
        unique_filename = f"{os.urandom(16).hex()}{file_extension}"
        file_path = UPLOAD_DIR / unique_filename

        # Ensure file path is within upload directory (defense in depth)
        if not file_path.resolve().is_relative_to(UPLOAD_DIR.resolve()):
            raise HTTPException(status_code=400, detail="Invalid file path")

        # Save the file
        with open(file_path, "wb") as buffer:
            buffer.write(file_content)

        # Return the file URL
        return {
            "filename": unique_filename,
            "original_name": sanitized_name,
            "url": f"/uploads/{unique_filename}",
            "size": file_path.stat().st_size
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="Upload failed")

@router.get("/files")
async def list_files(
    current_user: dict = Depends(get_current_user_permissions)
):
    """
    List all uploaded files
    """
    try:
        files = []
        for file_path in UPLOAD_DIR.iterdir():
            if file_path.is_file():
                files.append({
                    "filename": file_path.name,
                    "size": file_path.stat().st_size,
                    "url": f"/uploads/{file_path.name}"
                })
        return files
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list files: {str(e)}")

@router.get("/{filename}")
async def get_file(
    filename: str,
    current_user: dict = Depends(get_current_user_permissions)
):
    """
    Get a specific file
    """
    file_path = UPLOAD_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(file_path)

@router.delete("/{filename}")
async def delete_file(
    filename: str,
    current_user: dict = Depends(get_current_user_permissions)
):
    """
    Delete a specific file
    """
    file_path = UPLOAD_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    try:
        file_path.unlink()
        return {"message": "File deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete file: {str(e)}")
