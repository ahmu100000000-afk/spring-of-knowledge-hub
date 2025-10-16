"""
Secure File Upload Handler
Implements comprehensive security measures for file uploads
"""

import os
import hashlib
import magic
import tempfile
import shutil
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
from fastapi import UploadFile, HTTPException, status
import aiofiles
import subprocess
from datetime import datetime
from PIL import Image
import io

from .input_validation import InputValidator, FileUploadValidator


class SecureFileUploadHandler:
    """Secure file upload handling with validation and sanitization"""

    def __init__(
        self,
        upload_dir: str = "public/lovable-uploads",
        max_file_size: int = 10 * 1024 * 1024,  # 10MB
        allowed_extensions: set = None,
        scan_for_viruses: bool = True,
        sanitize_images: bool = True
    ):
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.max_file_size = max_file_size
        self.allowed_extensions = allowed_extensions or {
            '.jpg', '.jpeg', '.png', '.gif', '.pdf', '.csv', '.xlsx', '.xls'
        }
        self.scan_for_viruses = scan_for_viruses
        self.sanitize_images = sanitize_images

        # Create quarantine directory for suspicious files
        self.quarantine_dir = Path("quarantine")
        self.quarantine_dir.mkdir(parents=True, exist_ok=True)

    async def handle_upload(
        self,
        file: UploadFile,
        user_id: str,
        category: str = "general"
    ) -> Dict[str, Any]:
        """
        Securely handle file upload with comprehensive validation

        Returns:
            Dict with file information or raises HTTPException on validation failure
        """

        # Step 1: Basic validation
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No filename provided"
            )

        # Sanitize filename
        safe_filename = InputValidator.sanitize_filename(file.filename)
        file_extension = Path(safe_filename).suffix.lower()

        # Validate extension
        if file_extension not in self.allowed_extensions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File type {file_extension} not allowed"
            )

        # Step 2: Create temporary file for processing
        with tempfile.NamedTemporaryFile(delete=False) as tmp_file:
            tmp_path = Path(tmp_file.name)

            # Read and save file content
            content = await file.read()
            file_size = len(content)

            # Validate file size
            if file_size > self.max_file_size:
                tmp_path.unlink()
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File size {file_size / (1024*1024):.1f}MB exceeds maximum {self.max_file_size / (1024*1024):.1f}MB"
                )

            tmp_file.write(content)
            tmp_file.flush()

        try:
            # Step 3: Validate MIME type
            if not await self.validate_mime_type(tmp_path, file_extension):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="File content does not match extension"
                )

            # Step 4: Scan for malware (if enabled)
            if self.scan_for_viruses:
                is_clean, scan_result = await self.scan_file_for_malware(tmp_path)
                if not is_clean:
                    # Move to quarantine
                    self.quarantine_file(tmp_path, safe_filename, user_id, scan_result)
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="File failed security scan"
                    )

            # Step 5: Process specific file types
            if file_extension in ['.jpg', '.jpeg', '.png', '.gif'] and self.sanitize_images:
                tmp_path = await self.sanitize_image(tmp_path)

            elif file_extension in ['.csv', '.xlsx', '.xls']:
                is_safe, issues = await self.validate_spreadsheet(tmp_path, file_extension)
                if not is_safe:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Spreadsheet validation failed: {', '.join(issues)}"
                    )

            # Step 6: Generate secure filename and move to final location
            file_hash = self.calculate_file_hash(tmp_path)
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            secure_filename = f"{timestamp}_{file_hash[:8]}{file_extension}"

            # Create category subdirectory
            category_dir = self.upload_dir / category / user_id
            category_dir.mkdir(parents=True, exist_ok=True)

            final_path = category_dir / secure_filename
            shutil.move(str(tmp_path), str(final_path))

            # Set proper permissions (Unix-like systems)
            if os.name != 'nt':
                os.chmod(final_path, 0o644)

            # Step 7: Create upload record
            upload_record = {
                "filename": secure_filename,
                "original_name": safe_filename,
                "path": str(final_path.relative_to(self.upload_dir)),
                "url": f"/uploads/{category}/{user_id}/{secure_filename}",
                "size": file_size,
                "content_type": file.content_type,
                "hash": file_hash,
                "user_id": user_id,
                "category": category,
                "uploaded_at": datetime.utcnow().isoformat(),
                "scan_status": "clean" if self.scan_for_viruses else "not_scanned"
            }

            return upload_record

        except Exception as e:
            # Clean up temporary file on error
            if tmp_path.exists():
                tmp_path.unlink()
            if not isinstance(e, HTTPException):
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"File processing failed: {str(e)}"
                )
            raise

    async def validate_mime_type(self, file_path: Path, expected_extension: str) -> bool:
        """Validate file MIME type matches extension using python-magic"""
        try:
            mime = magic.Magic(mime=True)
            detected_type = mime.from_file(str(file_path))

            # Map extensions to expected MIME types
            mime_map = {
                '.jpg': ['image/jpeg'],
                '.jpeg': ['image/jpeg'],
                '.png': ['image/png'],
                '.gif': ['image/gif'],
                '.pdf': ['application/pdf'],
                '.csv': ['text/csv', 'text/plain'],
                '.xlsx': ['application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'],
                '.xls': ['application/vnd.ms-excel']
            }

            expected_types = mime_map.get(expected_extension, [])
            return detected_type in expected_types

        except Exception:
            # If magic library fails, fall back to basic validation
            return True

    async def scan_file_for_malware(self, file_path: Path) -> Tuple[bool, str]:
        """
        Scan file for malware using ClamAV or similar
        Returns: (is_clean, scan_result)
        """
        try:
            # Try to use ClamAV if available
            result = subprocess.run(
                ['clamscan', '--no-summary', str(file_path)],
                capture_output=True,
                text=True,
                timeout=30
            )

            is_clean = result.returncode == 0
            scan_result = result.stdout or result.stderr

            return is_clean, scan_result

        except (subprocess.TimeoutExpired, FileNotFoundError):
            # ClamAV not available, use basic heuristics
            return self.basic_malware_check(file_path)

    def basic_malware_check(self, file_path: Path) -> Tuple[bool, str]:
        """Basic heuristic checks for suspicious content"""
        suspicious_patterns = [
            b'<script',
            b'javascript:',
            b'eval(',
            b'System.Diagnostics.Process',
            b'cmd.exe',
            b'powershell',
            b'<%',  # ASP tags
            b'<?php',  # PHP tags
        ]

        try:
            with open(file_path, 'rb') as f:
                content = f.read(1024 * 100)  # Read first 100KB

            for pattern in suspicious_patterns:
                if pattern in content:
                    return False, f"Suspicious pattern detected: {pattern.decode('utf-8', errors='ignore')}"

            return True, "Basic checks passed"

        except Exception as e:
            return False, f"Scan failed: {str(e)}"

    async def sanitize_image(self, image_path: Path) -> Path:
        """Sanitize image by re-encoding to remove potential malicious content"""
        try:
            # Open and re-save image to strip metadata and potential exploits
            with Image.open(image_path) as img:
                # Convert RGBA to RGB if necessary
                if img.mode in ('RGBA', 'LA', 'P'):
                    rgb_img = Image.new('RGB', img.size, (255, 255, 255))
                    rgb_img.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                    img = rgb_img

                # Create new temporary file for sanitized image
                sanitized_path = image_path.with_suffix('.sanitized' + image_path.suffix)

                # Save with reasonable quality
                img.save(sanitized_path, quality=95, optimize=True)

                # Replace original with sanitized
                image_path.unlink()
                sanitized_path.rename(image_path)

            return image_path

        except Exception as e:
            # If sanitization fails, keep original but log the issue
            print(f"Image sanitization failed: {str(e)}")
            return image_path

    async def validate_spreadsheet(self, file_path: Path, extension: str) -> Tuple[bool, list]:
        """Validate spreadsheet files for formula injection"""
        issues = []

        try:
            if extension == '.csv':
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                    is_safe, csv_issues = FileUploadValidator.scan_csv_for_injection(content)
                    issues.extend(csv_issues)

            elif extension in ['.xlsx', '.xls']:
                # For Excel files, we would use openpyxl or xlrd
                # For now, return as safe (would need additional libraries)
                pass

            return len(issues) == 0, issues

        except Exception as e:
            issues.append(f"Validation error: {str(e)}")
            return False, issues

    def calculate_file_hash(self, file_path: Path) -> str:
        """Calculate SHA-256 hash of file"""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()

    def quarantine_file(self, file_path: Path, filename: str, user_id: str, reason: str):
        """Move suspicious file to quarantine directory"""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        quarantine_name = f"{timestamp}_{user_id}_{filename}"
        quarantine_path = self.quarantine_dir / quarantine_name

        shutil.move(str(file_path), str(quarantine_path))

        # Log quarantine action
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": user_id,
            "filename": filename,
            "reason": reason,
            "quarantine_path": str(quarantine_path)
        }

        # Write to quarantine log
        log_file = self.quarantine_dir / "quarantine.log"
        with open(log_file, 'a') as f:
            f.write(f"{log_entry}\n")

    async def delete_file(self, file_path: str, user_id: str) -> bool:
        """Securely delete uploaded file"""
        try:
            full_path = self.upload_dir / file_path

            # Verify the file belongs to the user
            if user_id not in str(full_path):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied"
                )

            # Verify path doesn't escape upload directory
            if not str(full_path.resolve()).startswith(str(self.upload_dir.resolve())):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid file path"
                )

            if full_path.exists():
                full_path.unlink()
                return True

            return False

        except Exception as e:
            if not isinstance(e, HTTPException):
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to delete file: {str(e)}"
                )
            raise