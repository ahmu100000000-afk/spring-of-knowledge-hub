"""
Comprehensive password validation and strength analysis system.
"""

import re
import math
import secrets
import string
import time
from typing import List, Dict, Any, Optional, Set
from collections import Counter
import unicodedata

from ..models.password import (
    PasswordValidationResult,
    PasswordStrength,
    PasswordRequirement,
    PasswordStrengthLevel,
    PasswordPolicyConfig,
    COMMON_PASSWORDS,
    KEYBOARD_PATTERNS
)


class PasswordValidator:
    """
    Comprehensive password validator with advanced security analysis.
    """

    def __init__(self, policy_config: Optional[PasswordPolicyConfig] = None):
        """
        Initialize password validator with policy configuration.

        Args:
            policy_config: Password policy configuration (uses default if None)
        """
        self.policy = policy_config or PasswordPolicyConfig()
        self._compile_patterns()

    def _compile_patterns(self):
        """Pre-compile regex patterns for performance."""
        self.patterns = {
            'uppercase': re.compile(r'[A-Z]'),
            'lowercase': re.compile(r'[a-z]'),
            'digits': re.compile(r'\d'),
            'special_chars': re.compile(f'[{re.escape(self.policy.special_chars)}]'),
            'repeated_chars': re.compile(r'(.)\1{' + str(self.policy.max_repeated_chars) + ',}'),
            'sequences': re.compile(r'(?:012|123|234|345|456|567|678|789|890|abc|bcd|cde|def|efg|fgh|ghi|hij|ijk|jkl|klm|lmn|mno|nop|opq|pqr|qrs|rst|stu|tuv|uvw|vwx|wxy|xyz)', re.IGNORECASE)
        }

    def validate_password(self, password: str) -> PasswordValidationResult:
        """
        Perform comprehensive password validation.

        Args:
            password: Password to validate

        Returns:
            Complete validation result with detailed analysis
        """
        start_time = time.time()

        # Check basic requirements
        requirements = self._check_requirements(password)

        # Calculate strength metrics
        strength = self._calculate_strength(password, requirements)

        # Generate validation result
        is_valid = all(req.met for req in requirements) and strength.score >= 60

        # Generate suggestions and warnings
        suggestions = self._generate_suggestions(password, requirements, strength)
        warnings = self._generate_warnings(password, requirements)

        # Calculate processing time
        processing_time = (time.time() - start_time) * 1000

        return PasswordValidationResult(
            is_valid=is_valid,
            score=strength.score,
            strength=strength,
            requirements=requirements,
            errors=[req.error_message for req in requirements if not req.met and req.error_message],
            warnings=warnings,
            suggestions=suggestions
        )

    def _check_requirements(self, password: str) -> List[PasswordRequirement]:
        """Check all password requirements."""
        requirements = []

        # Length requirement
        length_met = len(password) >= self.policy.min_length
        requirements.append(PasswordRequirement(
            name="length",
            met=length_met,
            description=f"Password must be at least {self.policy.min_length} characters long",
            min_value=self.policy.min_length,
            current_value=len(password),
            error_message=None if length_met else f"Password must be at least {self.policy.min_length} characters long (current: {len(password)})"
        ))

        # Uppercase requirement
        uppercase_count = len(self.patterns['uppercase'].findall(password))
        uppercase_met = not self.policy.require_uppercase or uppercase_count > 0
        requirements.append(PasswordRequirement(
            name="uppercase",
            met=uppercase_met,
            description="Password must contain at least one uppercase letter",
            min_value=1 if self.policy.require_uppercase else 0,
            current_value=uppercase_count,
            error_message=None if uppercase_met else "Password must contain at least one uppercase letter"
        ))

        # Lowercase requirement
        lowercase_count = len(self.patterns['lowercase'].findall(password))
        lowercase_met = not self.policy.require_lowercase or lowercase_count > 0
        requirements.append(PasswordRequirement(
            name="lowercase",
            met=lowercase_met,
            description="Password must contain at least one lowercase letter",
            min_value=1 if self.policy.require_lowercase else 0,
            current_value=lowercase_count,
            error_message=None if lowercase_met else "Password must contain at least one lowercase letter"
        ))

        # Digits requirement
        digit_count = len(self.patterns['digits'].findall(password))
        digits_met = not self.policy.require_digits or digit_count > 0
        requirements.append(PasswordRequirement(
            name="digits",
            met=digits_met,
            description="Password must contain at least one digit",
            min_value=1 if self.policy.require_digits else 0,
            current_value=digit_count,
            error_message=None if digits_met else "Password must contain at least one digit"
        ))

        # Special characters requirement
        special_count = len(self.patterns['special_chars'].findall(password))
        special_met = not self.policy.require_special_chars or special_count > 0
        requirements.append(PasswordRequirement(
            name="special_chars",
            met=special_met,
            description=f"Password must contain at least one special character ({self.policy.special_chars})",
            min_value=1 if self.policy.require_special_chars else 0,
            current_value=special_count,
            error_message=None if special_met else f"Password must contain at least one special character"
        ))

        # Entropy requirement
        entropy = self.calculate_entropy(password)
        entropy_met = entropy >= self.policy.min_entropy
        requirements.append(PasswordRequirement(
            name="entropy",
            met=entropy_met,
            description=f"Password must have sufficient entropy (minimum {self.policy.min_entropy} bits)",
            min_value=self.policy.min_entropy,
            current_value=round(entropy, 1),
            error_message=None if entropy_met else f"Password has insufficient entropy ({entropy:.1f} bits, minimum {self.policy.min_entropy})"
        ))

        # Common password check
        is_common = self.is_common_password(password)
        common_met = not self.policy.prevent_common_passwords or not is_common
        requirements.append(PasswordRequirement(
            name="not_common",
            met=common_met,
            description="Password must not be a common password",
            error_message=None if common_met else "Password is too common and easily guessable"
        ))

        # Repeated patterns check
        has_repeated = self.has_repeated_patterns(password)
        repeated_met = not self.policy.prevent_repeated_patterns or not has_repeated
        requirements.append(PasswordRequirement(
            name="no_repeated_patterns",
            met=repeated_met,
            description="Password must not contain repeated patterns",
            error_message=None if repeated_met else "Password contains repeated character patterns"
        ))

        # Keyboard patterns check
        has_keyboard = self.check_keyboard_patterns(password)
        keyboard_met = not self.policy.prevent_keyboard_patterns or not has_keyboard
        requirements.append(PasswordRequirement(
            name="no_keyboard_patterns",
            met=keyboard_met,
            description="Password must not contain keyboard sequences",
            error_message=None if keyboard_met else "Password contains keyboard sequences"
        ))

        return requirements

    def _calculate_strength(self, password: str, requirements: List[PasswordRequirement]) -> PasswordStrength:
        """Calculate comprehensive password strength."""
        entropy = self.calculate_entropy(password)

        # Base score from entropy (scaled to 0-100)
        base_score = min(100, (entropy / 100) * 100)

        # Bonus for meeting requirements
        requirement_bonus = sum(20 for req in requirements if req.met)

        # Penalty for common passwords
        if self.is_common_password(password):
            base_score *= 0.3

        # Penalty for repeated patterns
        if self.has_repeated_patterns(password):
            base_score *= 0.8

        # Penalty for keyboard patterns
        if self.check_keyboard_patterns(password):
            base_score *= 0.7

        # Calculate final score
        final_score = min(100, max(0, base_score + requirement_bonus))

        # Determine strength level
        if final_score < 30:
            level = PasswordStrengthLevel.WEAK
        elif final_score < 60:
            level = PasswordStrengthLevel.FAIR
        elif final_score < 80:
            level = PasswordStrengthLevel.GOOD
        else:
            level = PasswordStrengthLevel.STRONG

        # Estimate crack time (simplified calculation)
        crack_time = self._estimate_crack_time(entropy)

        # Get met and missing requirements
        met_requirements = [req.name for req in requirements if req.met]
        missing_requirements = [req.name for req in requirements if not req.met]

        return PasswordStrength(
            score=int(round(final_score)),
            level=level,
            entropy=entropy,
            crack_time_seconds=crack_time,
            requirements_met=met_requirements,
            missing_requirements=missing_requirements,
            suggestions=[]
        )

    def calculate_entropy(self, password: str) -> float:
        """
        Calculate Shannon entropy of the password.

        Args:
            password: Password to analyze

        Returns:
            Entropy in bits
        """
        if not password:
            return 0.0

        # Normalize password to handle unicode
        normalized = unicodedata.normalize('NFKD', password)

        # Count character frequencies
        char_counts = Counter(normalized)
        password_length = len(normalized)

        # Calculate Shannon entropy
        entropy = 0.0
        for count in char_counts.values():
            probability = count / password_length
            entropy -= probability * math.log2(probability)

        # Scale by password length for total entropy
        total_entropy = entropy * password_length

        return total_entropy

    def _estimate_crack_time(self, entropy: float) -> int:
        """
        Estimate time to crack password based on entropy.

        Args:
            entropy: Password entropy in bits

        Returns:
            Estimated crack time in seconds
        """
        # Assume 1 trillion guesses per second (modern hardware)
        guesses_per_second = 1e12

        # Calculate number of possible combinations
        combinations = 2 ** entropy

        # Estimate time (assuming half the combinations need to be tried on average)
        crack_time = combinations / (2 * guesses_per_second)

        return int(crack_time)

    def is_common_password(self, password: str) -> bool:
        """
        Check if password is in common password list.

        Args:
            password: Password to check

        Returns:
            True if password is common
        """
        password_lower = password.lower()

        # Direct match
        if password_lower in COMMON_PASSWORDS:
            return True

        # Check for variations
        for common in COMMON_PASSWORDS:
            # Check if password starts or ends with common password
            if password_lower.startswith(common) or password_lower.endswith(common):
                return True

            # Check for common password with numbers appended/prepended
            if re.match(rf'^\d+{common}$|^{common}\d+$', password_lower):
                return True

        return False

    def has_repeated_patterns(self, password: str) -> bool:
        """
        Detect repeated character patterns in password.

        Args:
            password: Password to analyze

        Returns:
            True if repeated patterns found
        """
        # Check for repeated characters
        if self.patterns['repeated_chars'].search(password):
            return True

        # Check for repeated sequences
        password_lower = password.lower()

        # Check for repeated 2-character sequences
        for i in range(len(password_lower) - 3):
            seq = password_lower[i:i+2]
            if password_lower[i+2:i+4] == seq:
                return True

        # Check for repeated 3-character sequences
        for i in range(len(password_lower) - 5):
            seq = password_lower[i:i+3]
            if password_lower[i+3:i+6] == seq:
                return True

        return False

    def check_keyboard_patterns(self, password: str) -> bool:
        """
        Detect keyboard sequence patterns in password.

        Args:
            password: Password to analyze

        Returns:
            True if keyboard patterns found
        """
        password_lower = password.lower()

        # Check against known keyboard patterns
        for pattern in KEYBOARD_PATTERNS:
            if pattern in password_lower:
                return True

        # Check for sequential characters
        if self.patterns['sequences'].search(password_lower):
            return True

        # Check for reverse sequences
        reversed_patterns = [p[::-1] for p in KEYBOARD_PATTERNS]
        for pattern in reversed_patterns:
            if pattern in password_lower:
                return True

        return False

    def _generate_suggestions(self, password: str, requirements: List[PasswordRequirement],
                            strength: PasswordStrength) -> List[str]:
        """Generate password improvement suggestions."""
        suggestions = []

        # Length suggestions
        if len(password) < self.policy.min_length:
            suggestions.append(f"Use at least {self.policy.min_length} characters")
        elif len(password) < 16:
            suggestions.append("Consider using 16+ characters for better security")

        # Character type suggestions
        unmet_requirements = [req for req in requirements if not req.met]
        for req in unmet_requirements:
            if req.name == "uppercase":
                suggestions.append("Add uppercase letters")
            elif req.name == "lowercase":
                suggestions.append("Add lowercase letters")
            elif req.name == "digits":
                suggestions.append("Add numbers")
            elif req.name == "special_chars":
                suggestions.append("Add special characters")

        # Entropy suggestions
        if strength.entropy < 60:
            suggestions.append("Use more character variety to increase entropy")

        # Pattern suggestions
        if self.has_repeated_patterns(password):
            suggestions.append("Avoid repeated characters or patterns")

        if self.check_keyboard_patterns(password):
            suggestions.append("Avoid keyboard sequences")

        # General suggestions
        if strength.score < 80:
            suggestions.append("Consider using a passphrase for better memorability and security")
            suggestions.append("Mix unrelated words for better security")

        return suggestions

    def _generate_warnings(self, password: str, requirements: List[PasswordRequirement]) -> List[str]:
        """Generate security warnings for the password."""
        warnings = []

        # Common password warning
        if self.is_common_password(password):
            warnings.append("This password is commonly used and easily guessable")

        # Pattern warnings
        if self.has_repeated_patterns(password):
            warnings.append("Password contains repeated patterns that are easy to guess")

        if self.check_keyboard_patterns(password):
            warnings.append("Password contains keyboard sequences that are easy to guess")

        # Length warnings
        if len(password) < 8:
            warnings.append("Very short passwords are easily compromised")

        # Entropy warnings
        entropy = self.calculate_entropy(password)
        if entropy < 30:
            warnings.append("Password has very low entropy and is vulnerable to attacks")

        return warnings

    def check_length(self, password: str) -> bool:
        """Check if password meets minimum length requirement."""
        return len(password) >= self.policy.min_length

    def check_uppercase(self, password: str) -> bool:
        """Check if password contains uppercase letters."""
        return bool(self.patterns['uppercase'].search(password))

    def check_lowercase(self, password: str) -> bool:
        """Check if password contains lowercase letters."""
        return bool(self.patterns['lowercase'].search(password))

    def check_digit(self, password: str) -> bool:
        """Check if password contains digits."""
        return bool(self.patterns['digits'].search(password))

    def check_special_char(self, password: str) -> bool:
        """Check if password contains special characters."""
        return bool(self.patterns['special_chars'].search(password))

    def check_entropy(self, password: str) -> bool:
        """Check if password meets minimum entropy requirement."""
        return self.calculate_entropy(password) >= self.policy.min_entropy

    def get_password_strength_score(self, password: str) -> PasswordStrength:
        """
        Get password strength assessment without full validation.

        Args:
            password: Password to assess

        Returns:
            Password strength assessment
        """
        requirements = self._check_requirements(password)
        return self._calculate_strength(password, requirements)


# Convenience function for quick validation
def validate_password(password: str, policy_config: Optional[PasswordPolicyConfig] = None) -> PasswordValidationResult:
    """
    Quick password validation function.

    Args:
        password: Password to validate
        policy_config: Optional policy configuration

    Returns:
        Validation result
    """
    validator = PasswordValidator(policy_config)
    return validator.validate_password(password)


# Function to generate secure random password
def generate_secure_password(length: int = 16, policy_config: Optional[PasswordPolicyConfig] = None) -> str:
    """
    Generate a secure random password that meets policy requirements.

    Args:
        length: Desired password length
        policy_config: Policy configuration to meet

    Returns:
        Generated password
    """
    policy = policy_config or PasswordPolicyConfig()

    # Ensure minimum length
    length = max(length, policy.min_length)

    # Character sets
    uppercase = string.ascii_uppercase
    lowercase = string.ascii_lowercase
    digits = string.digits
    special = policy.special_chars

    # Ensure all required character types are included
    password_chars = []

    if policy.require_uppercase:
        password_chars.append(secrets.choice(uppercase))

    if policy.require_lowercase:
        password_chars.append(secrets.choice(lowercase))

    if policy.require_digits:
        password_chars.append(secrets.choice(digits))

    if policy.require_special_chars:
        password_chars.append(secrets.choice(special))

    # Fill remaining length with random characters from all sets
    all_chars = ""
    if policy.require_uppercase:
        all_chars += uppercase
    if policy.require_lowercase:
        all_chars += lowercase
    if policy.require_digits:
        all_chars += digits
    if policy.require_special_chars:
        all_chars += special

    if not all_chars:
        all_chars = string.ascii_letters + string.digits  # Fallback

    # Add remaining characters
    remaining_length = length - len(password_chars)
    password_chars.extend(secrets.choice(all_chars) for _ in range(remaining_length))

    # Shuffle the password
    secrets.SystemRandom().shuffle(password_chars)

    return ''.join(password_chars)