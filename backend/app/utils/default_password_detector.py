"""
Default password detection system for student accounts.
"""

import re
import unicodedata
import string
from typing import Optional, Tuple, List
import hashlib
import secrets

from ..models.student import Student
from ..models.password import DefaultPasswordPattern


class DefaultPasswordDetector:
    """
    Detects and analyzes default student passwords to ensure they are changed.
    """

    def __init__(self):
        """Initialize the default password detector."""
        self.patterns = self._load_default_patterns()

    def _load_default_patterns(self) -> List[DefaultPasswordPattern]:
        """Load default password patterns for students."""
        return [
            DefaultPasswordPattern(
                pattern=r"^[a-zA-Z]+\.[a-zA-Z]+321$",
                description="Standard default format: firstname.grandfathername321",
                example="john.doe321"
            ),
            DefaultPasswordPattern(
                pattern=r"^[a-zA-Z]+\.[a-zA-Z]+123$",
                description="Alternative default format: firstname.grandfathername123",
                example="john.doe123"
            ),
            DefaultPasswordPattern(
                pattern=r"^[a-zA-Z]+\.[a-zA-Z]+2025$",
                description="Year-based default format: firstname.grandfathername2025",
                example="john.doe2025"
            ),
            DefaultPasswordPattern(
                pattern=r"^[a-zA-Z]+\.[a-zA-Z]+2024$",
                description="Previous year default format: firstname.grandfathername2024",
                example="john.doe2024"
            ),
            DefaultPasswordPattern(
                pattern=r"^[a-zA-Z]{3,}\d{3}$",
                description="Name + 3 digits format: firstname123",
                example="john123"
            ),
            DefaultPasswordPattern(
                pattern=r"^[a-zA-Z]+\d{4}$",
                description="Name + year format: firstname2025",
                example="john2025"
            ),
            DefaultPasswordPattern(
                pattern=r"^[a-zA-Z]+\d{6}$",
                description="Name + 6 digits format: firstname123456",
                example="john123456"
            )
        ]

    def is_default_student_password(self, password: str, student: Student) -> bool:
        """
        Check if the provided password matches expected default password format.

        Args:
            password: Password to check
            student: Student object for context

        Returns:
            True if password appears to be a default password
        """
        if not password or not student:
            return False

        # Normalize password for comparison
        normalized_password = self.normalize_password_for_comparison(password)

        # Check against expected default password format
        expected_default = self.generate_default_password_pattern(student)
        if expected_default and self._compare_passwords(normalized_password, expected_default):
            return True

        # Check against known default patterns
        for pattern in self.patterns:
            if pattern.is_active and re.match(pattern.pattern, normalized_password):
                # Verify it matches the student's name pattern
                if self._matches_student_pattern(normalized_password, student, pattern):
                    return True

        # Check against variations of student names
        name_variations = self._generate_name_variations(student)
        for variation in name_variations:
            if self._is_name_based_password(normalized_password, variation):
                return True

        # Check for simple patterns with student info
        if self._has_simple_student_pattern(normalized_password, student):
            return True

        return False

    def generate_default_password_pattern(self, student: Student) -> Optional[str]:
        """
        Generate the expected default password for a student.

        Args:
            student: Student object

        Returns:
            Expected default password format or None if insufficient data
        """
        if not student:
            return None

        # Extract name components
        first_name, grandfather_name = self.extract_name_components(student)

        if not first_name:
            return None

        # Use grandfather name if available, otherwise use last name
        second_name = grandfather_name or student.last_name

        if second_name:
            # Format: firstname.grandfathername321
            return f"{first_name.lower()}.{second_name.lower()}321"
        else:
            # Fallback: firstname321
            return f"{first_name.lower()}321"

    def normalize_name_for_password(self, name: str) -> str:
        """
        Normalize a name for password generation/comparison.

        Args:
            name: Name to normalize

        Returns:
            Normalized name
        """
        if not name:
            return ""

        # Remove accents and diacritics
        normalized = unicodedata.normalize('NFKD', name)
        ascii_name = normalized.encode('ascii', 'ignore').decode('ascii')

        # Convert to lowercase and remove special characters except hyphens and apostrophes
        cleaned = re.sub(r"[^a-zA-Z\s\-']", "", ascii_name.lower())

        # Replace spaces, hyphens, and apostrophes with nothing (concatenate)
        final_name = re.sub(r"[\s\-']", "", cleaned)

        return final_name.strip()

    def normalize_password_for_comparison(self, password: str) -> str:
        """
        Normalize password for secure comparison.

        Args:
            password: Password to normalize

        Returns:
            Normalized password
        """
        if not password:
            return ""

        # Convert to lowercase
        normalized = password.lower().strip()

        # Remove common whitespace variations
        normalized = re.sub(r"\s+", "", normalized)

        return normalized

    def extract_name_components(self, student: Student) -> Tuple[str, Optional[str]]:
        """
        Extract first name and grandfather name from student data.

        Args:
            student: Student object

        Returns:
            Tuple of (first_name, grandfather_name)
        """
        first_name = self.normalize_name_for_password(student.first_name or "")
        grandfather_name = None

        # Try grandfather name first
        if student.grandfather_name:
            grandfather_name = self.normalize_name_for_password(student.grandfather_name)
        # Fallback to last name if no grandfather name
        elif student.last_name:
            grandfather_name = self.normalize_name_for_password(student.last_name)

        # Try to extract from father's name if no grandfather name
        if not grandfather_name and student.father_name:
            father_name = self.normalize_name_for_password(student.father_name)
            # Take first part of father's name if it's multiple words
            grandfather_name = father_name.split()[0] if father_name else None

        return first_name, grandfather_name

    def _compare_passwords(self, password1: str, password2: str) -> bool:
        """
        Securely compare two passwords using constant-time comparison.

        Args:
            password1: First password
            password2: Second password

        Returns:
            True if passwords match
        """
        if len(password1) != len(password2):
            return False

        # Use constant-time comparison to prevent timing attacks
        return secrets.compare_digest(password1.encode(), password2.encode())

    def _matches_student_pattern(self, password: str, student: Student, pattern: DefaultPasswordPattern) -> bool:
        """
        Check if password matches the specific pattern for the given student.

        Args:
            password: Normalized password to check
            student: Student object
            pattern: Pattern to match against

        Returns:
            True if password matches student's pattern
        """
        first_name, grandfather_name = self.extract_name_components(student)

        if not first_name:
            return False

        # Generate expected password based on pattern
        if "firstname.grandfathername" in pattern.description.lower():
            if grandfather_name:
                expected = f"{first_name}.{grandfather_name}"
                # Try different suffixes
                for suffix in ["321", "123", "2025", "2024"]:
                    if password == f"{expected}{suffix}":
                        return True
        elif "firstname" in pattern.description.lower():
            # Pattern with just first name
            for suffix in ["321", "123", "2025", "2024", "123456"]:
                if password == f"{first_name}{suffix}":
                    return True

        return False

    def _generate_name_variations(self, student: Student) -> List[str]:
        """
        Generate various name combinations for password checking.

        Args:
            student: Student object

        Returns:
            List of name variations
        """
        variations = []

        first_name, grandfather_name = self.extract_name_components(student)

        if first_name:
            variations.append(first_name)

            # Add initials
            if len(first_name) >= 3:
                variations.append(first_name[:3])

            if grandfather_name:
                variations.append(grandfather_name)
                variations.append(f"{first_name}.{grandfather_name}")
                variations.append(f"{first_name}{grandfather_name}")

                # Combine with initials
                if len(grandfather_name) >= 3:
                    variations.append(f"{first_name}.{grandfather_name[:3]}")

        # Add student ID variations (partial)
        if student.student_id:
            student_id = student.student_id.lower()
            # Take last 4-6 digits
            if len(student_id) >= 4:
                variations.append(student_id[-4:])
                variations.append(student_id[-6:])

        return variations

    def _is_name_based_password(self, password: str, name_variation: str) -> bool:
        """
        Check if password is based on a name variation.

        Args:
            password: Normalized password
            name_variation: Name variation to check

        Returns:
            True if password appears to be based on the name
        """
        if not name_variation or len(name_variation) < 3:
            return False

        # Direct match
        if password == name_variation:
            return True

        # Password starts with name
        if password.startswith(name_variation):
            # Check if the suffix is simple (numbers, common patterns)
            suffix = password[len(name_variation):]
            if self._is_simple_suffix(suffix):
                return True

        # Password ends with name
        if password.endswith(name_variation):
            # Check if the prefix is simple
            prefix = password[:-len(name_variation)]
            if self._is_simple_prefix(prefix):
                return True

        # Name is in the middle
        if name_variation in password:
            # Check if it's surrounded by simple patterns
            parts = password.split(name_variation)
            if len(parts) == 2 and self._is_simple_prefix(parts[0]) and self._is_simple_suffix(parts[1]):
                return True

        return False

    def _is_simple_suffix(self, suffix: str) -> bool:
        """
        Check if a suffix is a simple, predictable pattern.

        Args:
            suffix: Suffix to check

        Returns:
            True if suffix is simple
        """
        if not suffix:
            return True

        # All digits
        if suffix.isdigit():
            return True

        # Common simple suffixes
        simple_suffixes = ["123", "321", "2024", "2025", "2023", "2022", "1", "12", "1234"]
        if suffix in simple_suffixes:
            return True

        # Sequential digits
        if re.match(r"^(?:012|123|234|345|456|567|678|789|890)+$", suffix):
            return True

        # Same digit repeated
        if re.match(r"^(\d)\1+$", suffix):
            return True

        return False

    def _is_simple_prefix(self, prefix: str) -> bool:
        """
        Check if a prefix is a simple, predictable pattern.

        Args:
            prefix: Prefix to check

        Returns:
            True if prefix is simple
        """
        if not prefix:
            return True

        # All digits
        if prefix.isdigit():
            return True

        # Common simple prefixes
        simple_prefixes = ["123", "321", "2024", "2025", "2023", "2022", "1", "12"]
        if prefix in simple_prefixes:
            return True

        # Sequential digits
        if re.match(r"^(?:012|123|234|345|456|567|678|789|890)+$", prefix):
            return True

        return False

    def _has_simple_student_pattern(self, password: str, student: Student) -> bool:
        """
        Check if password uses simple patterns with student information.

        Args:
            password: Normalized password
            student: Student object

        Returns:
            True if password has simple student pattern
        """
        # Check if password contains student ID parts
        if student.student_id:
            student_id = student.student_id.lower()
            # Check for partial matches
            for length in [4, 5, 6]:
                if len(student_id) >= length:
                    part = student_id[-length:]
                    if part in password:
                        return True

        # Check for birth year patterns
        if student.date_of_birth:
            birth_year = str(student.date_of_birth.year)
            if birth_year in password:
                return True

        # Check for admission year patterns
        if student.admission_date:
            admission_year = str(student.admission_date.year)
            if admission_year in password:
                return True

        # Check for grade level patterns
        if student.grade_level:
            grade = str(student.grade_level)
            if grade in password:
                return True

        return False

    def analyze_password_risk(self, password: str, student: Student) -> dict:
        """
        Analyze password risk factors related to default patterns.

        Args:
            password: Password to analyze
            student: Student object

        Returns:
            Dictionary with risk analysis
        """
        risks = {
            "is_default": False,
            "risk_score": 0,
            "risk_factors": [],
            "suggestions": []
        }

        normalized_password = self.normalize_password_for_comparison(password)

        # Check if it's a default password
        if self.is_default_student_password(password, student):
            risks["is_default"] = True
            risks["risk_score"] += 100
            risks["risk_factors"].append("Matches default password pattern")
            risks["suggestions"].append("Immediately change this default password")

        # Check for name-based patterns
        name_variations = self._generate_name_variations(student)
        for variation in name_variations:
            if self._is_name_based_password(normalized_password, variation):
                risks["risk_score"] += 50
                risks["risk_factors"].append(f"Based on name: {variation}")
                risks["suggestions"].append("Avoid using your name in passwords")
                break

        # Check for student info patterns
        if self._has_simple_student_pattern(normalized_password, student):
            risks["risk_score"] += 30
            risks["risk_factors"].append("Contains student information")
            risks["suggestions"].append("Avoid using student ID or personal info in passwords")

        # Categorize risk level
        if risks["risk_score"] >= 80:
            risks["risk_level"] = "critical"
        elif risks["risk_score"] >= 50:
            risks["risk_level"] = "high"
        elif risks["risk_score"] >= 30:
            risks["risk_level"] = "medium"
        else:
            risks["risk_level"] = "low"

        return risks

    def generate_secure_alternative(self, student: Student, length: int = 16) -> str:
        """
        Generate a secure password suggestion for a student.

        Args:
            student: Student object
            length: Desired password length

        Returns:
            Secure password suggestion
        """
        # Use a mix of random words and numbers for memorability
        word_list = [
            "ocean", "mountain", "river", "forest", "desert", "island", "valley", "cloud",
            "star", "moon", "sun", "rain", "wind", "snow", "fire", "earth", "sky", "storm"
        ]

        # Select random words
        import secrets
        words = [secrets.choice(word_list) for _ in range(3)]

        # Add some random numbers
        numbers = ''.join(str(secrets.randbelow(10)) for _ in range(3))

        # Combine with special characters
        special_chars = "!@#$%^&*"
        special = secrets.choice(special_chars)

        # Create password
        password = f"{words[0]}{words[1]}{numbers}{special}{words[2]}"

        # Ensure minimum length
        while len(password) < length:
            password += secrets.choice(string.ascii_lowercase)

        # Shuffle for security
        password_list = list(password)
        secrets.SystemRandom().shuffle(password_list)
        return ''.join(password_list)