"""
Password Validation Service

Comprehensive password validation service for student authentication.
Implements strong password policies, entropy calculations, and security checks.
"""

import re
import math
import secrets
from typing import Dict, List, Tuple, Optional, Set
from datetime import datetime, timedelta


class PasswordValidationError(Exception):
    """Custom exception for password validation failures"""
    pass


class PasswordValidationService:
    """Service for validating passwords with comprehensive security checks"""

    # Password complexity requirements
    MIN_LENGTH = 8
    MAX_LENGTH = 128
    MIN_ENTROPY = 50.0  # Minimum entropy score

    # Character sets for entropy calculation
    LOWERCASE = 26
    UPPERCASE = 26
    DIGITS = 10
    SPECIAL_CHARS = 32  # Common special characters

    # Common patterns to reject
    COMMON_PATTERNS = [
        r'12345678', r'abcdefgh', r'password', r'qwerty', r'admin',
        r'letmein', r'welcome', r'monkey', r'dragon', r'football',
        r'baseball', r'superman', r'whatever', r'123456789', r'123123',
        r'password123', r'admin123', r'root123', r'test123'
    ]

    # Default password patterns to reject
    DEFAULT_PASSWORD_PATTERNS = [
        r'^student\d+$',  # student123456
        r'^\d{4,}$',  # 1234, 12345678
        r'^[a-zA-Z]+\d+$',  # abc123, student2024
        r'^default\d*$',  # default, default123
        r'^temp\d*$',  # temp, temp123
        r'^change\d*$',  # change, changeme
    ]

    # Sequences to detect
    SEQUENCES = {
        'alpha': ['abcdefghijklmnopqrstuvwxyz', 'zyxwvutsrqponmlkjihgfedcba'],
        'numeric': ['0123456789', '9876543210'],
        'qwerty': [
            'qwertyuiop', 'asdfghjkl', 'zxcvbnm',
            'qazwsxedcrfvtgbyhnujmikolp',  # diagonal
        ],
        'qwerty_reverse': [
            'poiuytrewq', 'lkjhgfdsa', 'mnbvcxz',
            'polikujmnhytgbvfredcxswqaz'  # diagonal reverse
        ]
    }

    def __init__(self):
        """Initialize the password validation service"""
        self._compiled_patterns = None
        self._compile_patterns()

    def _compile_patterns(self):
        """Pre-compile regex patterns for performance"""
        self._compiled_patterns = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.COMMON_PATTERNS + self.DEFAULT_PASSWORD_PATTERNS
        ]

    def check_password_length(self, password: str) -> Tuple[bool, Optional[str]]:
        """
        Check if password meets minimum length requirements

        Args:
            password: Password to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        if len(password) < self.MIN_LENGTH:
            return False, f"Password must be at least {self.MIN_LENGTH} characters long"

        if len(password) > self.MAX_LENGTH:
            return False, f"Password must not exceed {self.MAX_LENGTH} characters"

        return True, None

    def check_password_complexity(self, password: str) -> Dict[str, bool]:
        """
        Check password complexity requirements

        Args:
            password: Password to validate

        Returns:
            Dictionary with complexity check results
        """
        complexity = {
            'lowercase': bool(re.search(r'[a-z]', password)),
            'uppercase': bool(re.search(r'[A-Z]', password)),
            'digit': bool(re.search(r'\d', password)),
            'special_char': bool(re.search(r'[!@#$%^&*()_+\-=\[\]{};:\'",.<>/?\\|`~]', password)),
            'no_whitespace': not bool(re.search(r'\s', password)),
        }

        return complexity

    def calculate_password_entropy(self, password: str) -> float:
        """
        Calculate password entropy based on character set diversity

        Args:
            password: Password to analyze

        Returns:
            Entropy score as float
        """
        if not password:
            return 0.0

        charset_size = 0

        # Determine character sets used
        if re.search(r'[a-z]', password):
            charset_size += self.LOWERCASE
        if re.search(r'[A-Z]', password):
            charset_size += self.UPPERCASE
        if re.search(r'\d', password):
            charset_size += self.DIGITS
        if re.search(r'[!@#$%^&*()_+\-=\[\]{};:\'",.<>/?\\|`~]', password):
            charset_size += self.SPECIAL_CHARS

        # Calculate entropy: log2(charset_size^length)
        entropy = len(password) * math.log2(max(charset_size, 1))

        # Bonus points for length
        length_bonus = min(len(password) - self.MIN_LENGTH, 20) * 0.5

        return entropy + length_bonus

    def detect_common_patterns(self, password: str) -> List[str]:
        """
        Detect common or predictable patterns in password

        Args:
            password: Password to analyze

        Returns:
            List of detected patterns
        """
        detected_patterns = []
        password_lower = password.lower()

        # Check against compiled patterns
        for pattern in self._compiled_patterns:
            if pattern.search(password_lower):
                detected_patterns.append("common_pattern")
                break

        # Check for sequences
        if self._contains_sequences(password):
            detected_patterns.append("sequence")

        # Check for repeated characters
        if self._has_repeated_characters(password):
            detected_patterns.append("repeated_chars")

        # Check for keyboard patterns
        if self._has_keyboard_patterns(password):
            detected_patterns.append("keyboard_pattern")

        return detected_patterns

    def _contains_sequences(self, password: str, min_sequence_length: int = 3) -> bool:
        """
        Check if password contains sequential characters

        Args:
            password: Password to check
            min_sequence_length: Minimum length of sequence to detect

        Returns:
            True if sequence detected
        """
        password_lower = password.lower()

        for seq_type, sequences in self.SEQUENCES.items():
            for sequence in sequences:
                for i in range(len(sequence) - min_sequence_length + 1):
                    seq_fragment = sequence[i:i + min_sequence_length]
                    if seq_fragment in password_lower:
                        return True

        return False

    def _has_repeated_characters(self, password: str, max_repeats: int = 2) -> bool:
        """
        Check if password has excessive repeated characters

        Args:
            password: Password to check
            max_repeats: Maximum allowed consecutive repeats

        Returns:
            True if too many repeats detected
        """
        for i in range(len(password) - max_repeats):
            if len(set(password[i:i + max_repeats + 1])) == 1:
                return True
        return False

    def _has_keyboard_patterns(self, password: str) -> bool:
        """
        Check for keyboard adjacency patterns

        Args:
            password: Password to check

        Returns:
            True if keyboard pattern detected
        """
        # Simple keyboard adjacency check
        keyboard_rows = [
            'qwertyuiop',
            'asdfghjkl',
            'zxcvbnm',
            '1234567890'
        ]

        password_lower = password.lower()

        for row in keyboard_rows:
            for i in range(len(row) - 1):
                adjacent_pair = row[i:i + 2]
                if adjacent_pair in password_lower:
                    return True

        return False

    def validate_password_history(self, student_id: str, new_password: str,
                                 password_history: List[str], max_history: int = 5) -> Tuple[bool, Optional[str]]:
        """
        Validate that new password is not in recent password history

        Args:
            student_id: Student identifier
            new_password: New password to validate
            password_history: List of previous password hashes
            max_history: Maximum number of previous passwords to check

        Returns:
            Tuple of (is_valid, error_message)
        """
        from ..utils.auth import verify_password

        # Check against recent passwords
        for old_password_hash in password_history[-max_history:]:
            if verify_password(new_password, old_password_hash):
                return False, "Cannot reuse a recent password"

        return True, None

    def get_password_strength_score(self, password: str) -> Tuple[int, List[str], List[str]]:
        """
        Calculate overall password strength score

        Args:
            password: Password to evaluate

        Returns:
            Tuple of (score, requirements_met, missing_requirements)
        """
        score = 0
        requirements_met = []
        missing_requirements = []

        # Length check
        length_valid, length_error = self.check_password_length(password)
        if length_valid:
            score += 20
            requirements_met.append("minimum_length")
        else:
            missing_requirements.append(length_error)

        # Complexity checks
        complexity = self.check_password_complexity(password)

        if complexity['lowercase']:
            score += 15
            requirements_met.append("lowercase_letter")
        else:
            missing_requirements.append("At least one lowercase letter")

        if complexity['uppercase']:
            score += 15
            requirements_met.append("uppercase_letter")
        else:
            missing_requirements.append("At least one uppercase letter")

        if complexity['digit']:
            score += 15
            requirements_met.append("digit")
        else:
            missing_requirements.append("At least one digit")

        if complexity['special_char']:
            score += 15
            requirements_met.append("special_character")
        else:
            missing_requirements.append("At least one special character")

        if complexity['no_whitespace']:
            score += 5
            requirements_met.append("no_whitespace")
        else:
            missing_requirements.append("No whitespace allowed")

        # Entropy check
        entropy = self.calculate_password_entropy(password)
        if entropy >= self.MIN_ENTROPY:
            score += 15
            requirements_met.append("entropy_threshold")
        else:
            missing_requirements.append(f"Password entropy too low (minimum: {self.MIN_ENTROPY})")

        # Pattern detection (deduct points for bad patterns)
        detected_patterns = self.detect_common_patterns(password)
        if not detected_patterns:
            score += 10
            requirements_met.append("no_common_patterns")
        else:
            score -= 20  # Deduct points for common patterns
            missing_requirements.append("Password contains common patterns")

        # Ensure score is within bounds
        score = max(0, min(100, score))

        return score, requirements_met, missing_requirements

    def validate_new_password(self, password: str, confirm_password: str) -> Tuple[bool, List[str]]:
        """
        Comprehensive validation for new password

        Args:
            password: New password to validate
            confirm_password: Password confirmation

        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        errors = []

        # Check if passwords match
        if password != confirm_password:
            errors.append("Passwords do not match")

        # Length validation
        length_valid, length_error = self.check_password_length(password)
        if not length_valid:
            errors.append(length_error)

        # Complexity validation
        complexity = self.check_password_complexity(password)
        if not complexity['lowercase']:
            errors.append("Password must contain at least one lowercase letter")

        if not complexity['uppercase']:
            errors.append("Password must contain at least one uppercase letter")

        if not complexity['digit']:
            errors.append("Password must contain at least one digit")

        if not complexity['special_char']:
            errors.append("Password must contain at least one special character")

        if not complexity['no_whitespace']:
            errors.append("Password cannot contain whitespace")

        # Entropy validation
        entropy = self.calculate_password_entropy(password)
        if entropy < self.MIN_ENTROPY:
            errors.append(f"Password entropy too low: {entropy:.1f} (minimum: {self.MIN_ENTROPY})")

        # Pattern validation
        detected_patterns = self.detect_common_patterns(password)
        if detected_patterns:
            errors.append("Password contains common or predictable patterns")

        # Check for default password patterns
        for pattern in self.DEFAULT_PASSWORD_PATTERNS:
            if re.search(pattern, password.lower()):
                errors.append("Password cannot be in default format")
                break

        return len(errors) == 0, errors

    def generate_secure_password(self, length: int = 16) -> str:
        """
        Generate a secure random password

        Args:
            length: Desired password length

        Returns:
            Securely generated password
        """
        if length < self.MIN_LENGTH:
            length = self.MIN_LENGTH

        # Ensure we have all required character types
        characters = []

        # Add at least one of each required type
        characters.append(secrets.choice('abcdefghijklmnopqrstuvwxyz'))
        characters.append(secrets.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ'))
        characters.append(secrets.choice('0123456789'))
        characters.append(secrets.choice('!@#$%^&*()_+-=[]{}|;:,.<>?'))

        # Fill the rest with random characters from all sets
        all_chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*()_+-=[]{}|;:,.<>?'

        for _ in range(length - len(characters)):
            characters.append(secrets.choice(all_chars))

        # Shuffle the characters to avoid predictable patterns
        secrets.SystemRandom().shuffle(characters)

        return ''.join(characters)

    def is_password_strong(self, password: str) -> bool:
        """
        Quick check if password meets minimum strength requirements

        Args:
            password: Password to check

        Returns:
            True if password meets minimum requirements
        """
        score, _, missing = self.get_password_strength_score(password)
        return score >= 70 and len(missing) == 0


# Global instance for use throughout the application
password_validation_service = PasswordValidationService()