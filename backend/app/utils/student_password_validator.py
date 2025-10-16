"""
Password validation utilities for student authentication
"""
import re
import math
from typing import Dict, List, Tuple
from ..models.student import Student


def validate_password_strength(password: str) -> Dict[str, any]:
    """
    Validate password strength against security requirements

    Args:
        password: The password to validate

    Returns:
        Dictionary with validation results and details
    """
    if not password:
        return {
            "is_valid": False,
            "score": 0,
            "entropy": 0,
            "requirements": {
                "length": False,
                "uppercase": False,
                "lowercase": False,
                "numbers": False,
                "special_chars": False
            },
            "feedback": ["Password cannot be empty"]
        }

    requirements = {
        "length": len(password) >= 8,
        "uppercase": bool(re.search(r'[A-Z]', password)),
        "lowercase": bool(re.search(r'[a-z]', password)),
        "numbers": bool(re.search(r'\d', password)),
        "special_chars": bool(re.search(r'[!@#$%^&*(),.?":{}|<>]', password))
    }

    feedback = []
    if not requirements["length"]:
        feedback.append("Password must be at least 8 characters long")
    if not requirements["uppercase"]:
        feedback.append("Password must contain at least one uppercase letter")
    if not requirements["lowercase"]:
        feedback.append("Password must contain at least one lowercase letter")
    if not requirements["numbers"]:
        feedback.append("Password must contain at least one number")
    if not requirements["special_chars"]:
        feedback.append("Password must contain at least one special character")

    # Calculate password strength score
    score = sum(requirements.values())

    # Calculate entropy
    entropy = calculate_password_entropy(password)

    is_valid = all(requirements.values()) and entropy >= 40  # Minimum entropy threshold

    return {
        "is_valid": is_valid,
        "score": score,
        "entropy": entropy,
        "requirements": requirements,
        "feedback": feedback if not is_valid else []
    }


def calculate_password_entropy(password: str) -> float:
    """
    Calculate the entropy of a password based on character set size and length

    Args:
        password: The password to analyze

    Returns:
        Entropy value in bits
    """
    if not password:
        return 0

    # Determine character set size
    charset_size = 0
    if re.search(r'[a-z]', password):
        charset_size += 26  # lowercase letters
    if re.search(r'[A-Z]', password):
        charset_size += 26  # uppercase letters
    if re.search(r'\d', password):
        charset_size += 10  # numbers
    if re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        charset_size += 32  # common special characters (approximate)

    # If no specific patterns found, use all possible characters
    if charset_size == 0:
        charset_size = 95  # all printable ASCII characters

    # Calculate entropy: log2(charset_size^length) = length * log2(charset_size)
    entropy = len(password) * math.log2(charset_size)

    return round(entropy, 2)


def check_password_requirements(password: str) -> List[str]:
    """
    Check password against all security requirements and return list of violations

    Args:
        password: The password to check

    Returns:
        List of requirement violations (empty if all requirements met)
    """
    violations = []

    if len(password) < 8:
        violations.append("Password must be at least 8 characters long")

    if not re.search(r'[a-z]', password):
        violations.append("Password must contain at least one lowercase letter")

    if not re.search(r'[A-Z]', password):
        violations.append("Password must contain at least one uppercase letter")

    if not re.search(r'\d', password):
        violations.append("Password must contain at least one number")

    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        violations.append("Password must contain at least one special character")

    # Check for common weak patterns
    if re.search(r'(.)\1{2,}', password):  # Three or more repeated characters
        violations.append("Password should not contain three or more repeated characters")

    if re.search(r'123|abc|qwe|password|admin|student', password.lower()):
        violations.append("Password should not contain common patterns or words")

    # Check entropy
    entropy = calculate_password_entropy(password)
    if entropy < 40:
        violations.append(f"Password entropy is too low ({entropy} bits). Minimum 40 bits required")

    return violations


def is_default_password_format(password: str, student: Student) -> bool:
    """
    Check if the password matches the default format for students

    Default format: {firstname}.{grandfathername}321

    Args:
        password: The password to check
        student: Student object with name information

    Returns:
        True if password matches default format, False otherwise
    """
    if not password or not student:
        return False

    # Get the relevant name fields
    first_name = (student.first_name or "").strip().lower()
    grandfather_name = (student.grandfather_name or "").strip().lower()

    # Handle missing grandfather_name - use empty string
    if not grandfather_name:
        expected_prefix = first_name
    else:
        expected_prefix = f"{first_name}.{grandfather_name}"

    # Normalize the password for comparison
    normalized_password = password.lower().strip()

    # Expected default password format
    expected_default = f"{expected_prefix}321"

    return normalized_password == expected_default


def detect_default_password(student: Student, password: str) -> bool:
    """
    Detect if the student is using the default password format

    Args:
        student: Student object
        password: The password to check

    Returns:
        True if using default password format, False otherwise
    """
    return is_default_password_format(password, student)


def generate_default_password(student: Student) -> str:
    """
    Generate the default password for a student based on their name

    Args:
        student: Student object with name information

    Returns:
        Default password string
    """
    first_name = (student.first_name or "").strip().lower()
    grandfather_name = (student.grandfather_name or "").strip().lower()

    # Handle missing grandfather_name
    if not grandfather_name:
        prefix = first_name
    else:
        prefix = f"{first_name}.{grandfather_name}"

    return f"{prefix}321"


def normalize_name_for_password(name: str) -> str:
    """
    Normalize a name for password generation by removing special characters and spaces

    Args:
        name: The name to normalize

    Returns:
        Normalized name string
    """
    if not name:
        return ""

    # Remove spaces and special characters, keep only letters and dots
    normalized = re.sub(r'[^a-zA-Z.]', '', name.strip())

    # Convert to lowercase
    return normalized.lower()


def validate_password_change(current_password: str, new_password: str, student: Student) -> Dict[str, any]:
    """
    Validate password change request

    Args:
        current_password: The current password provided by user
        new_password: The new password to set
        student: Student object for default password detection

    Returns:
        Dictionary with validation results
    """
    from ..utils.auth import verify_password

    result = {
        "is_valid": True,
        "errors": [],
        "warnings": []
    }

    # Check if current password is provided
    if not current_password:
        result["is_valid"] = False
        result["errors"].append("Current password is required")
        return result

    # Verify current password (assuming we have access to student's password hash)
    if student.password_hash:
        if not verify_password(current_password, student.password_hash):
            result["is_valid"] = False
            result["errors"].append("Current password is incorrect")
            return result

    # Validate new password strength
    password_validation = validate_password_strength(new_password)
    if not password_validation["is_valid"]:
        result["is_valid"] = False
        result["errors"].extend(password_validation["feedback"])

    # Check if new password is same as current
    if current_password == new_password:
        result["warnings"].append("New password should be different from current password")

    # Check if new password is still the default format
    if is_default_password_format(new_password, student):
        result["warnings"].append("New password should not be in the default format")

    return result