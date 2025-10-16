"""
Input Validation and Sanitization Utilities
Provides comprehensive input validation to prevent injection attacks
"""

import re
import html
from typing import Any, Optional, Union, List, Dict
from pathlib import Path
import mimetypes
import hashlib
from datetime import datetime
from bson import ObjectId


class InputValidator:
    """Comprehensive input validation utilities"""

    # Allowed file extensions for different upload types
    ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.svg', '.webp'}
    ALLOWED_DOCUMENT_EXTENSIONS = {'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.csv', '.txt'}
    ALLOWED_IMPORT_EXTENSIONS = {'.csv', '.xlsx', '.xls'}

    # Regex patterns for validation
    EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    PHONE_PATTERN = re.compile(r'^\+?[1-9]\d{1,14}$')  # E.164 format
    ALPHANUMERIC_PATTERN = re.compile(r'^[a-zA-Z0-9]+$')
    NAME_PATTERN = re.compile(r'^[a-zA-Z\s\-\'\.]+$')
    USERNAME_PATTERN = re.compile(r'^[a-zA-Z0-9_\-\.]+$')

    # MongoDB injection patterns
    MONGODB_OPERATORS = {
        '$where', '$regex', '$ne', '$gt', '$gte', '$lt', '$lte', '$in', '$nin',
        '$or', '$and', '$not', '$nor', '$exists', '$type', '$expr', '$jsonSchema',
        '$mod', '$text', '$where', '$geoWithin', '$geoIntersects', '$near',
        '$nearSphere', '$all', '$elemMatch', '$size', '$bitsAllClear', '$bitsAllSet',
        '$bitsAnyClear', '$bitsAnySet'
    }

    # SQL injection patterns (for future SQL database support)
    SQL_INJECTION_PATTERNS = [
        r'(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE|UNION|FROM|WHERE|AND|OR)\b)',
        r'(--|\||;|\/\*|\*\/|@@|@|char|nchar|varchar|nvarchar|alter|begin|cast|create|cursor|declare|delete|drop|end|exec|execute|fetch|insert|kill|select|sys|sysobjects|syscolumns|table|update)',
        r'(\bx[0-9a-fA-F]+\b|\b0x[0-9a-fA-F]+\b)',  # Hex encoding
        r'(\'|\"|`|\\)',  # Quote characters
    ]

    # XSS patterns
    XSS_PATTERNS = [
        r'<script[^>]*>.*?</script>',
        r'javascript:',
        r'on\w+\s*=',  # Event handlers
        r'<iframe[^>]*>',
        r'<object[^>]*>',
        r'<embed[^>]*>',
        r'<applet[^>]*>',
        r'<meta[^>]*>',
        r'<link[^>]*>',
        r'<style[^>]*>.*?</style>',
        r'expression\s*\(',
        r'import\s+',
        r'vbscript:',
        r'livescript:',
        r'data:text/html',
    ]

    @classmethod
    def validate_email(cls, email: str) -> bool:
        """Validate email format"""
        if not email or not isinstance(email, str):
            return False
        return bool(cls.EMAIL_PATTERN.match(email.lower()))

    @classmethod
    def validate_phone(cls, phone: str) -> bool:
        """Validate phone number format"""
        if not phone or not isinstance(phone, str):
            return False
        # Remove spaces and dashes for validation
        phone_clean = re.sub(r'[\s\-\(\)]', '', phone)
        return bool(cls.PHONE_PATTERN.match(phone_clean))

    @classmethod
    def validate_name(cls, name: str, min_length: int = 2, max_length: int = 100) -> bool:
        """Validate person name"""
        if not name or not isinstance(name, str):
            return False
        if len(name) < min_length or len(name) > max_length:
            return False
        return bool(cls.NAME_PATTERN.match(name))

    @classmethod
    def validate_username(cls, username: str, min_length: int = 3, max_length: int = 30) -> bool:
        """Validate username"""
        if not username or not isinstance(username, str):
            return False
        if len(username) < min_length or len(username) > max_length:
            return False
        return bool(cls.USERNAME_PATTERN.match(username))

    @classmethod
    def sanitize_html(cls, text: str) -> str:
        """Sanitize HTML content to prevent XSS"""
        if not text:
            return ""
        # HTML escape special characters
        return html.escape(text)

    @classmethod
    def sanitize_mongodb_input(cls, data: Any) -> Any:
        """Sanitize input to prevent MongoDB injection"""
        if isinstance(data, str):
            # Check for MongoDB operators
            for operator in cls.MONGODB_OPERATORS:
                if operator in data:
                    # Escape or reject the operator
                    data = data.replace(operator, "")
            return data

        elif isinstance(data, dict):
            sanitized = {}
            for key, value in data.items():
                # Check if key is a MongoDB operator
                if key in cls.MONGODB_OPERATORS:
                    # Skip operators in user input
                    continue
                sanitized[key] = cls.sanitize_mongodb_input(value)
            return sanitized

        elif isinstance(data, list):
            return [cls.sanitize_mongodb_input(item) for item in data]

        return data

    @classmethod
    def validate_object_id(cls, object_id: str) -> bool:
        """Validate MongoDB ObjectId"""
        try:
            ObjectId(object_id)
            return True
        except:
            return False

    @classmethod
    def validate_file_type(cls, filename: str, allowed_extensions: set = None) -> bool:
        """Validate file type based on extension"""
        if not filename:
            return False

        file_extension = Path(filename).suffix.lower()

        if allowed_extensions:
            return file_extension in allowed_extensions

        # Default to document and image extensions
        all_allowed = cls.ALLOWED_IMAGE_EXTENSIONS | cls.ALLOWED_DOCUMENT_EXTENSIONS
        return file_extension in all_allowed

    @classmethod
    def validate_file_content_type(cls, filename: str, content_type: str) -> bool:
        """Validate file content type matches extension"""
        expected_type, _ = mimetypes.guess_type(filename)
        if not expected_type:
            return False
        return content_type.startswith(expected_type.split('/')[0])

    @classmethod
    def sanitize_filename(cls, filename: str) -> str:
        """Sanitize filename to prevent path traversal and other attacks"""
        if not filename:
            return ""

        # Remove path components
        filename = Path(filename).name

        # Remove special characters except dots and hyphens
        filename = re.sub(r'[^\w\s\-\.]', '', filename)

        # Limit length
        max_length = 255
        if len(filename) > max_length:
            name, ext = Path(filename).stem, Path(filename).suffix
            filename = name[:max_length - len(ext)] + ext

        return filename

    @classmethod
    def check_xss_patterns(cls, text: str) -> bool:
        """Check for potential XSS patterns"""
        if not text:
            return False

        text_lower = text.lower()
        for pattern in cls.XSS_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE | re.DOTALL):
                return True
        return False

    @classmethod
    def validate_url(cls, url: str) -> bool:
        """Validate URL format"""
        if not url or not isinstance(url, str):
            return False
        # Basic URL validation using regex
        url_pattern = re.compile(
            r'^https?://'  # http:// or https://
            r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
            r'localhost|'  # localhost...
            r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
            r'(?::\d+)?'  # optional port
            r'(?:/?|[/?]\S+)$', re.IGNORECASE)
        return bool(url_pattern.match(url))

    @classmethod
    def validate_date(cls, date_str: str, format: str = "%Y-%m-%d") -> bool:
        """Validate date string format"""
        try:
            datetime.strptime(date_str, format)
            return True
        except:
            return False

    @classmethod
    def validate_json_structure(cls, data: dict, required_fields: list) -> tuple[bool, list]:
        """Validate JSON structure has required fields"""
        missing_fields = []
        for field in required_fields:
            if field not in data:
                missing_fields.append(field)

        return len(missing_fields) == 0, missing_fields

    @classmethod
    def sanitize_search_query(cls, query: str, max_length: int = 100) -> str:
        """Sanitize search query input"""
        if not query:
            return ""

        # Truncate to max length
        query = query[:max_length]

        # Remove MongoDB operators
        for operator in cls.MONGODB_OPERATORS:
            query = query.replace(operator, "")

        # Escape special regex characters
        query = re.escape(query)

        return query

    @classmethod
    def validate_pagination_params(cls, skip: int, limit: int, max_limit: int = 1000) -> tuple[int, int]:
        """Validate and sanitize pagination parameters"""
        skip = max(0, min(skip, 1000000))  # Max 1M offset
        limit = max(1, min(limit, max_limit))
        return skip, limit


class PasswordValidator:
    """Password strength validation"""

    MIN_LENGTH = 8
    REQUIRE_UPPERCASE = True
    REQUIRE_LOWERCASE = True
    REQUIRE_DIGITS = True
    REQUIRE_SPECIAL = True
    SPECIAL_CHARACTERS = "!@#$%^&*()_+-=[]{}|;:,.<>?"

    @classmethod
    def validate_password_strength(cls, password: str) -> tuple[bool, list]:
        """Validate password strength and return issues"""
        issues = []

        if len(password) < cls.MIN_LENGTH:
            issues.append(f"Password must be at least {cls.MIN_LENGTH} characters long")

        if cls.REQUIRE_UPPERCASE and not any(c.isupper() for c in password):
            issues.append("Password must contain at least one uppercase letter")

        if cls.REQUIRE_LOWERCASE and not any(c.islower() for c in password):
            issues.append("Password must contain at least one lowercase letter")

        if cls.REQUIRE_DIGITS and not any(c.isdigit() for c in password):
            issues.append("Password must contain at least one digit")

        if cls.REQUIRE_SPECIAL and not any(c in cls.SPECIAL_CHARACTERS for c in password):
            issues.append("Password must contain at least one special character")

        # Check for common patterns
        if cls.has_common_patterns(password):
            issues.append("Password contains common patterns or sequences")

        return len(issues) == 0, issues

    @classmethod
    def has_common_patterns(cls, password: str) -> bool:
        """Check for common weak patterns"""
        password_lower = password.lower()

        # Common weak passwords
        common_passwords = {
            'password', '12345678', 'qwerty', 'abc123', 'password123',
            'admin', 'letmein', 'welcome', 'monkey', 'dragon'
        }

        for common in common_passwords:
            if common in password_lower:
                return True

        # Sequential patterns
        sequences = ['abcd', '1234', 'qwer', 'asdf']
        for seq in sequences:
            if seq in password_lower:
                return True

        return False

    @classmethod
    def generate_strong_password(cls, length: int = 16) -> str:
        """Generate a cryptographically strong password"""
        import secrets
        import string

        alphabet = string.ascii_letters + string.digits + cls.SPECIAL_CHARACTERS
        while True:
            password = ''.join(secrets.choice(alphabet) for _ in range(length))
            # Ensure it meets all requirements
            if cls.validate_password_strength(password)[0]:
                return password


class FileUploadValidator:
    """File upload validation"""

    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB default
    ALLOWED_MIME_TYPES = {
        'image/jpeg', 'image/png', 'image/gif', 'image/webp',
        'application/pdf', 'text/csv',
        'application/vnd.ms-excel',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    }

    @classmethod
    def validate_file_upload(
        cls,
        filename: str,
        content_type: str,
        file_size: int,
        allowed_extensions: set = None,
        max_size: int = None
    ) -> tuple[bool, str]:
        """Comprehensive file upload validation"""

        # Validate file size
        max_size = max_size or cls.MAX_FILE_SIZE
        if file_size > max_size:
            return False, f"File size exceeds maximum allowed size of {max_size / (1024*1024):.1f}MB"

        # Validate filename
        sanitized_filename = InputValidator.sanitize_filename(filename)
        if sanitized_filename != filename:
            return False, "Filename contains invalid characters"

        # Validate extension
        if not InputValidator.validate_file_type(filename, allowed_extensions):
            return False, "File type not allowed"

        # Validate MIME type
        if content_type not in cls.ALLOWED_MIME_TYPES:
            return False, f"Content type {content_type} not allowed"

        # Validate content type matches extension
        if not InputValidator.validate_file_content_type(filename, content_type):
            return False, "File extension does not match content type"

        return True, "Validation passed"

    @classmethod
    def scan_csv_for_injection(cls, csv_content: str) -> tuple[bool, list]:
        """Scan CSV content for injection attacks"""
        issues = []

        # Check for formula injection
        dangerous_prefixes = ['=', '+', '-', '@', '\t=', '\t+', '\t-', '\t@']
        lines = csv_content.split('\n')

        for line_num, line in enumerate(lines, 1):
            cells = line.split(',')
            for cell_num, cell in enumerate(cells, 1):
                cell = cell.strip().strip('"')
                for prefix in dangerous_prefixes:
                    if cell.startswith(prefix):
                        issues.append(f"Potential formula injection at line {line_num}, cell {cell_num}")

        return len(issues) == 0, issues