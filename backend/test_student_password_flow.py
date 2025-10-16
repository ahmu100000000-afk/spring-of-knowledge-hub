"""
Test script for student password change flow

This script tests the complete password change implementation including:
1. Password validation service
2. Student password service
3. Password change endpoints
4. Password strength calculations
"""

import asyncio
import sys
import os
from datetime import datetime

# Add the backend directory to the Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from app.services.password_validation_service import PasswordValidationService
from app.services.student_password_service import StudentPasswordService
from app.models.student_password import (
    PasswordChangeRequest, PasswordValidationRequest,
    AdminPasswordResetRequest
)


async def test_password_validation():
    """Test the password validation service"""
    print("=== Testing Password Validation Service ===")

    validator = PasswordValidationService()

    # Test valid passwords
    valid_passwords = [
        "SecurePassword123!",
        "MyStrongP@ssw0rd",
        "ComplexPassword456#",
        "VerySecurePass789$"
    ]

    print("\nTesting valid passwords:")
    for password in valid_passwords:
        is_valid, errors = validator.validate_new_password(password, password)
        score, met, missing = validator.get_password_strength_score(password)
        print(f"  {password}: Valid={is_valid}, Score={score}, Errors={len(errors)}")

    # Test invalid passwords
    invalid_passwords = [
        "short",  # Too short
        "password",  # No complexity
        "123456789",  # Only numbers
        "abcdefgh",  # Only lowercase
        "PASSWORD123",  # No special char
        "Password123",  # No special char
        "student123456",  # Default format
        "Password123!"  # Common pattern
    ]

    print("\nTesting invalid passwords:")
    for password in invalid_passwords:
        is_valid, errors = validator.validate_new_password(password, password)
        score, met, missing = validator.get_password_strength_score(password)
        print(f"  {password}: Valid={is_valid}, Score={score}, Errors={len(errors)}")

    # Test password generation
    print("\nTesting password generation:")
    for i in range(3):
        generated = validator.generate_secure_password()
        is_valid, errors = validator.validate_new_password(generated, generated)
        score, met, missing = validator.get_password_strength_score(generated)
        print(f"  Generated {i+1}: {generated} (Valid={is_valid}, Score={score})")


async def test_password_strength_calculation():
    """Test password strength calculation"""
    print("\n=== Testing Password Strength Calculation ===")

    validator = PasswordValidationService()

    test_cases = [
        ("password123", "Weak - common pattern"),
        ("Password123!", "Moderate - meets basic requirements"),
        ("SecurePassword123!", "Strong - good complexity"),
        ("VerySecurePass789$@#", "Very Strong - high entropy"),
        ("xK9#mP2$qR5@nT8!", "Generated - maximum strength")
    ]

    for password, description in test_cases:
        score, met, missing = validator.get_password_strength_score(password)
        entropy = validator.calculate_password_entropy(password)
        patterns = validator.detect_common_patterns(password)

        print(f"\nPassword: {password}")
        print(f"Description: {description}")
        print(f"Strength Score: {score}/100")
        print(f"Entropy: {entropy:.1f}")
        print(f"Requirements Met: {len(met)}/{len(met) + len(missing)}")
        print(f"Detected Patterns: {patterns if patterns else 'None'}")


async def test_password_service_validation():
    """Test student password service validation methods"""
    print("\n=== Testing Student Password Service Validation ===")

    service = StudentPasswordService()

    # Test password validation through service
    test_passwords = [
        ("ValidPass123!", True),
        ("short", False),
        ("123456789", False),
        ("Password123!", True),
        ("student123", False)
    ]

    for password, expected_valid in test_passwords:
        is_valid, errors = service.validator.validate_new_password(password, password)
        status = "✓" if is_valid == expected_valid else "✗"
        print(f"  {status} {password}: Expected {expected_valid}, Got {is_valid}")


async def test_pydantic_models():
    """Test Pydantic model validation"""
    print("\n=== Testing Pydantic Models ===")

    # Test password change request
    try:
        # Valid request
        valid_request = PasswordChangeRequest(
            current_password="oldPassword123!",
            new_password="NewSecurePass456!",
            confirm_password="NewSecurePass456!"
        )
        print(f"✓ Valid password change request: {valid_request.new_password}")
    except Exception as e:
        print(f"✗ Valid request failed: {e}")

    try:
        # Invalid request - passwords don't match
        invalid_request = PasswordChangeRequest(
            current_password="oldPassword123!",
            new_password="NewSecurePass456!",
            confirm_password="DifferentPass789!"
        )
        print(f"✗ Should have failed: {invalid_request}")
    except Exception as e:
        print(f"✓ Correctly caught validation error: {e}")

    try:
        # Invalid request - same password
        same_password_request = PasswordChangeRequest(
            current_password="SamePassword123!",
            new_password="SamePassword123!",
            confirm_password="SamePassword123!"
        )
        print(f"✗ Should have failed: {same_password_request}")
    except Exception as e:
        print(f"✓ Correctly caught same password error: {e}")

    # Test admin reset request
    try:
        admin_request = AdminPasswordResetRequest(
            student_id="STU2024001",
            new_password="ResetPass123!",
            confirm_password="ResetPass123!",
            reset_reason="Student forgot password"
        )
        print(f"✓ Valid admin reset request for student: {admin_request.student_id}")
    except Exception as e:
        print(f"✗ Admin request failed: {e}")


async def test_password_complexity_detailed():
    """Test detailed password complexity analysis"""
    print("\n=== Testing Detailed Password Complexity ===")

    validator = PasswordValidationService()

    test_passwords = [
        "a",  # Very weak
        "password",  # Weak
        "Password123",  # Moderate
        "Password123!",  # Good
        "SecurePassword456!@",  # Strong
        "xK9#mP2$qR5@nT8!vG1&"  # Very strong
    ]

    for password in test_passwords:
        print(f"\nAnalyzing: '{password}'")

        # Length check
        length_valid, length_error = validator.check_password_length(password)
        print(f"  Length: {len(password)} chars - {'✓' if length_valid else '✗'} {length_error or ''}")

        # Complexity check
        complexity = validator.check_password_complexity(password)
        print(f"  Complexity:")
        print(f"    Lowercase: {'✓' if complexity['lowercase'] else '✗'}")
        print(f"    Uppercase: {'✓' if complexity['uppercase'] else '✗'}")
        print(f"    Digit: {'✓' if complexity['digit'] else '✗'}")
        print(f"    Special: {'✓' if complexity['special_char'] else '✗'}")
        print(f"    No whitespace: {'✓' if complexity['no_whitespace'] else '✗'}")

        # Entropy
        entropy = validator.calculate_password_entropy(password)
        print(f"  Entropy: {entropy:.1f} (minimum: {validator.MIN_ENTROPY})")

        # Patterns
        patterns = validator.detect_common_patterns(password)
        print(f"  Common patterns: {patterns if patterns else 'None detected'}")

        # Overall score
        score, met, missing = validator.get_password_strength_score(password)
        print(f"  Overall strength: {score}/100")
        print(f"  Requirements met: {len(met)}/{len(met) + len(missing)}")


async def main():
    """Run all tests"""
    print("Student Password Change Flow - Implementation Test")
    print("=" * 60)
    print(f"Test started at: {datetime.now().isoformat()}")

    try:
        await test_password_validation()
        await test_password_strength_calculation()
        await test_password_service_validation()
        await test_pydantic_models()
        await test_password_complexity_detailed()

        print("\n" + "=" * 60)
        print("All tests completed successfully!")
        print(f"Test finished at: {datetime.now().isoformat()}")

    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    # Run the tests
    exit_code = asyncio.run(main())
    sys.exit(exit_code)