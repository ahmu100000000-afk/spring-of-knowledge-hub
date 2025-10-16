"""
Comprehensive tests for password validation system.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch

from app.models.password import (
    PasswordValidationResult,
    PasswordStrength,
    PasswordStrengthLevel,
    PasswordRequirement,
    PasswordPolicyConfig,
    PasswordHistoryEntry,
    PasswordChangeRequest,
    PasswordSecurityEvent
)
from app.models.student import Student
from app.utils.password_validator import PasswordValidator, validate_password, generate_secure_password
from app.utils.default_password_detector import DefaultPasswordDetector
from app.services.password_history_service import PasswordHistoryService


class TestPasswordValidator:
    """Test cases for PasswordValidator class."""

    def test_default_initialization(self):
        """Test validator initialization with default policy."""
        validator = PasswordValidator()
        assert validator.policy.min_length == 12
        assert validator.policy.require_uppercase is True
        assert validator.policy.require_lowercase is True
        assert validator.policy.require_digits is True
        assert validator.policy.require_special_chars is True

    def test_custom_policy_initialization(self):
        """Test validator initialization with custom policy."""
        custom_policy = PasswordPolicyConfig(
            min_length=8,
            require_uppercase=False,
            require_digits=False
        )
        validator = PasswordValidator(custom_policy)
        assert validator.policy.min_length == 8
        assert validator.policy.require_uppercase is False
        assert validator.policy.require_digits is False

    def test_strong_password_validation(self):
        """Test validation of a strong password."""
        validator = PasswordValidator()
        password = "MySecureP@ssw0rd123!"

        result = validator.validate_password(password)

        assert result.is_valid is True
        assert result.score >= 80
        assert result.strength.level == PasswordStrengthLevel.STRONG
        assert len(result.errors) == 0

    def test_weak_password_validation(self):
        """Test validation of a weak password."""
        validator = PasswordValidator()
        password = "password"

        result = validator.validate_password(password)

        assert result.is_valid is False
        assert result.score < 30
        assert result.strength.level == PasswordStrengthLevel.WEAK
        assert len(result.errors) > 0

    def test_password_length_requirement(self):
        """Test password length requirement validation."""
        validator = PasswordValidator()

        # Test too short password
        short_password = "Abc123!"
        result = validator.validate_password(short_password)
        length_req = next(req for req in result.requirements if req.name == "length")
        assert length_req.met is False
        assert "at least 12 characters" in length_req.error_message

        # Test sufficient length
        long_password = "Abcdefghij123!"
        result = validator.validate_password(long_password)
        length_req = next(req for req in result.requirements if req.name == "length")
        assert length_req.met is True

    def test_uppercase_requirement(self):
        """Test uppercase letter requirement."""
        validator = PasswordValidator()

        # Test without uppercase
        password = "mysecurepassword123!"
        result = validator.validate_password(password)
        uppercase_req = next(req for req in result.requirements if req.name == "uppercase")
        assert uppercase_req.met is False

        # Test with uppercase
        password = "Mysecurepassword123!"
        result = validator.validate_password(password)
        uppercase_req = next(req for req in result.requirements if req.name == "uppercase")
        assert uppercase_req.met is True

    def test_lowercase_requirement(self):
        """Test lowercase letter requirement."""
        validator = PasswordValidator()

        # Test without lowercase
        password = "MYSECUREPASSWORD123!"
        result = validator.validate_password(password)
        lowercase_req = next(req for req in result.requirements if req.name == "lowercase")
        assert lowercase_req.met is False

        # Test with lowercase
        password = "Mysecurepassword123!"
        result = validator.validate_password(password)
        lowercase_req = next(req for req in result.requirements if req.name == "lowercase")
        assert lowercase_req.met is True

    def test_digit_requirement(self):
        """Test digit requirement."""
        validator = PasswordValidator()

        # Test without digits
        password = "MySecurePassword!"
        result = validator.validate_password(password)
        digit_req = next(req for req in result.requirements if req.name == "digits")
        assert digit_req.met is False

        # Test with digits
        password = "MySecurePassword123!"
        result = validator.validate_password(password)
        digit_req = next(req for req in result.requirements if req.name == "digits")
        assert digit_req.met is True

    def test_special_character_requirement(self):
        """Test special character requirement."""
        validator = PasswordValidator()

        # Test without special characters
        password = "MySecurePassword123"
        result = validator.validate_password(password)
        special_req = next(req for req in result.requirements if req.name == "special_chars")
        assert special_req.met is False

        # Test with special characters
        password = "MySecurePassword123!"
        result = validator.validate_password(password)
        special_req = next(req for req in result.requirements if req.name == "special_chars")
        assert special_req.met is True

    def test_entropy_calculation(self):
        """Test password entropy calculation."""
        validator = PasswordValidator()

        # Test low entropy password
        password = "aaaaaaaaaaaa"
        entropy = validator.calculate_entropy(password)
        assert entropy < 10

        # Test high entropy password
        password = "MySecureP@ssw0rd123!"
        entropy = validator.calculate_entropy(password)
        assert entropy > 50

    def test_common_password_detection(self):
        """Test common password detection."""
        validator = PasswordValidator()

        # Test common passwords
        common_passwords = ["password", "123456", "qwerty", "admin"]
        for password in common_passwords:
            assert validator.is_common_password(password) is True

        # Test uncommon password
        uncommon_password = "MySecureP@ssw0rd123!"
        assert validator.is_common_password(uncommon_password) is False

    def test_repeated_patterns_detection(self):
        """Test repeated pattern detection."""
        validator = PasswordValidator()

        # Test passwords with repeated patterns
        repeated_passwords = ["aaaabbbbcccc", "abcabcabc", "123123123"]
        for password in repeated_passwords:
            assert validator.has_repeated_patterns(password) is True

        # Test password without repeated patterns
        normal_password = "MySecureP@ssw0rd123!"
        assert validator.has_repeated_patterns(normal_password) is False

    def test_keyboard_patterns_detection(self):
        """Test keyboard pattern detection."""
        validator = PasswordValidator()

        # Test keyboard patterns
        keyboard_passwords = ["qwerty", "asdfgh", "123456", "qazwsx"]
        for password in keyboard_passwords:
            assert validator.check_keyboard_patterns(password) is True

        # Test non-keyboard pattern
        normal_password = "MySecureP@ssw0rd123!"
        assert validator.check_keyboard_patterns(normal_password) is False

    def test_password_strength_scoring(self):
        """Test password strength scoring."""
        validator = PasswordValidator()

        # Test different strength levels
        weak_password = "password"
        weak_result = validator.validate_password(weak_password)
        assert weak_result.strength.level == PasswordStrengthLevel.WEAK
        assert weak_result.strength.score < 30

        strong_password = "MySecureP@ssw0rd123!"
        strong_result = validator.validate_password(strong_password)
        assert strong_result.strength.level in [PasswordStrengthLevel.GOOD, PasswordStrengthLevel.STRONG]
        assert strong_result.strength.score >= 70

    def test_password_suggestions_generation(self):
        """Test password improvement suggestions."""
        validator = PasswordValidator()

        # Test weak password suggestions
        weak_password = "password"
        result = validator.validate_password(weak_password)
        assert len(result.suggestions) > 0
        assert any("uppercase" in suggestion.lower() for suggestion in result.suggestions)
        assert any("special" in suggestion.lower() for suggestion in result.suggestions)

    def test_functional_validate_password(self):
        """Test the standalone validate_password function."""
        password = "MySecureP@ssw0rd123!"
        result = validate_password(password)

        assert isinstance(result, PasswordValidationResult)
        assert result.is_valid is True


class TestDefaultPasswordDetector:
    """Test cases for DefaultPasswordDetector class."""

    def test_default_pattern_detection(self):
        """Test default password pattern detection."""
        detector = DefaultPasswordDetector()

        # Create mock student
        student = Student(
            id="1",
            student_id="SCH-2025-00001",
            first_name="John",
            grandfather_name="Doe",
            created_at=datetime.utcnow()
        )

        # Test default password format
        default_password = "john.doe321"
        assert detector.is_default_student_password(default_password, student) is True

        # Test non-default password
        secure_password = "MySecureP@ssw0rd123!"
        assert detector.is_default_student_password(secure_password, student) is False

    def test_name_normalization(self):
        """Test name normalization for password generation."""
        detector = DefaultPasswordDetector()

        # Test various name formats
        test_names = [
            ("John", "john"),
            ("Álvaro", "alvaro"),
            ("Mary-Jane", "maryjane"),
            ("O'Connor", "oconnor"),
            ("Jean Paul", "jeanpaul")
        ]

        for original, expected in test_names:
            normalized = detector.normalize_name_for_password(original)
            assert normalized == expected

    def test_name_component_extraction(self):
        """Test extraction of name components."""
        detector = DefaultPasswordDetector()

        # Test student with complete name
        student = Student(
            id="1",
            first_name="John",
            grandfather_name="William",
            last_name="Smith",
            created_at=datetime.utcnow()
        )

        first_name, grandfather_name = detector.extract_name_components(student)
        assert first_name == "john"
        assert grandfather_name == "william"

    def test_password_risk_analysis(self):
        """Test password risk analysis."""
        detector = DefaultPasswordDetector()

        student = Student(
            id="1",
            student_id="SCH-2025-00001",
            first_name="John",
            grandfather_name="Doe",
            created_at=datetime.utcnow()
        )

        # Test default password risk
        default_password = "john.doe321"
        risk = detector.analyze_password_risk(default_password, student)
        assert risk["is_default"] is True
        assert risk["risk_score"] >= 100
        assert risk["risk_level"] == "critical"

        # Test secure password risk
        secure_password = "MySecureP@ssw0rd123!"
        risk = detector.analyze_password_risk(secure_password, student)
        assert risk["is_default"] is False
        assert risk["risk_score"] < 50

    def test_generate_default_password_pattern(self):
        """Test default password pattern generation."""
        detector = DefaultPasswordDetector()

        student = Student(
            id="1",
            first_name="John",
            grandfather_name="Doe",
            created_at=datetime.utcnow()
        )

        pattern = detector.generate_default_password_pattern(student)
        assert pattern == "john.doe321"

    def test_secure_alternative_generation(self):
        """Test secure password alternative generation."""
        detector = DefaultPasswordDetector()

        student = Student(
            id="1",
            first_name="John",
            created_at=datetime.utcnow()
        )

        alternative = detector.generate_secure_alternative(student)
        assert len(alternative) >= 12
        assert not detector.is_default_student_password(alternative, student)


class TestPasswordHistoryService:
    """Test cases for PasswordHistoryService class."""

    @pytest.fixture
    def mock_db(self):
        """Create a mock database instance."""
        return Mock()

    @pytest.fixture
    def password_service(self, mock_db):
        """Create password history service with mock database."""
        return PasswordHistoryService(mock_db)

    def test_service_initialization(self, mock_db):
        """Test service initialization."""
        policy = PasswordPolicyConfig(password_history_count=3)
        service = PasswordHistoryService(mock_db, policy)

        assert service.db == mock_db
        assert service.policy.password_history_count == 3
        assert service.validator.policy.password_history_count == 3

    @pytest.mark.asyncio
    async def test_add_to_password_history(self, password_service, mock_db):
        """Test adding password to history."""
        # Mock database operations
        mock_collection = Mock()
        mock_db.password_history = mock_collection
        mock_result = Mock()
        mock_result.inserted_id = ObjectId()
        mock_collection.insert_one.return_value = mock_result
        mock_collection.delete_many.return_value = Mock(deleted_count=0)

        student_id = "SCH-2025-00001"
        password_hash = "hashed_password"

        entry_id = await password_service.add_to_password_history(
            student_id, password_hash
        )

        assert entry_id is not None
        mock_collection.insert_one.assert_called_once()

    @pytest.mark.asyncio
    async def test_check_password_history_empty(self, password_service, mock_db):
        """Test password history check with empty history."""
        # Mock empty history
        mock_collection = Mock()
        mock_db.password_history = mock_collection
        mock_collection.find.return_value.sort.return_value.limit.return_value = []

        student_id = "SCH-2025-00001"
        new_password = "NewSecureP@ssw0rd123!"

        result = await password_service.check_password_history(student_id, new_password)

        assert result is True  # No history, so password is safe

    @pytest.mark.asyncio
    async def test_check_password_history_with_existing_password(self, password_service, mock_db):
        """Test password history check with existing password."""
        # Create history entries
        existing_entry = PasswordHistoryEntry(
            id="1",
            student_id="SCH-2025-00001",
            password_hash="pbkdf2_sha256$salt$hash",
            created_at=datetime.utcnow()
        )

        # Mock database operations
        mock_collection = Mock()
        mock_db.password_history = mock_collection

        # Mock async iteration
        async def mock_async_iter():
            yield existing_entry.dict()

        mock_cursor = Mock()
        mock_cursor.__aiter__ = Mock(return_value=mock_async_iter())
        mock_collection.find.return_value.sort.return_value.limit.return_value = mock_cursor

        student_id = "SCH-2025-00001"
        # Use the same hash as in history for testing
        new_password = "SamePassword"

        with patch.object(password_service, '_hash_password', return_value=existing_entry.password_hash):
            result = await password_service.check_password_history(student_id, new_password)

        assert result is False  # Password exists in history

    @pytest.mark.asyncio
    async def test_validate_password_change_success(self, password_service, mock_db):
        """Test successful password change validation."""
        # Mock database operations
        mock_collection = Mock()
        mock_db.password_history = mock_collection
        mock_db.password_security_events = Mock()

        # Mock empty history and successful event logging
        mock_cursor = Mock()
        mock_cursor.__aiter__ = Mock(return_value=async_iter([]))
        mock_collection.find.return_value.sort.return_value.limit.return_value = mock_cursor
        mock_db.password_security_events.insert_one.return_value = Mock(inserted_id=ObjectId())

        student_id = "SCH-2025-00001"
        new_password = "MySecureP@ssw0rd123!"
        confirm_password = "MySecureP@ssw0rd123!"

        result = await password_service.validate_password_change(
            student_id, None, new_password, confirm_password
        )

        assert result["success"] is True
        assert len(result["errors"]) == 0
        assert result["validation_result"] is not None

    @pytest.mark.asyncio
    async def test_validate_password_change_mismatch(self, password_service, mock_db):
        """Test password change validation with mismatched passwords."""
        mock_db.password_security_events = Mock()
        mock_db.password_security_events.insert_one.return_value = Mock(inserted_id=ObjectId())

        student_id = "SCH-2025-00001"
        new_password = "MySecureP@ssw0rd123!"
        confirm_password = "DifferentPassword"

        result = await password_service.validate_password_change(
            student_id, None, new_password, confirm_password
        )

        assert result["success"] is False
        assert "do not match" in result["errors"][0]

    @pytest.mark.asyncio
    async def test_get_password_change_frequency(self, password_service, mock_db):
        """Test getting password change frequency."""
        # Mock aggregation result
        mock_collection = Mock()
        mock_db.password_history = mock_collection
        mock_collection.aggregate.return_value.to_list.return_value = [
            {
                "total_changes": 5,
                "first_change": datetime.utcnow() - timedelta(days=15),
                "last_change": datetime.utcnow(),
                "default_passwords": 2
            }
        ]

        student_id = "SCH-2025-00001"
        frequency = await password_service.get_password_change_frequency(student_id, 30)

        assert frequency["total_changes"] == 5
        assert frequency["default_passwords"] == 2
        assert frequency["period_days"] == 30

    def test_password_hashing(self, password_service):
        """Test password hashing functionality."""
        password = "MySecureP@ssw0rd123!"
        hash1 = password_service._hash_password(password)
        hash2 = password_service._hash_password(password)

        # Same password should produce different hashes due to salt
        assert hash1 != hash2
        assert hash1.startswith("pbkdf2_sha256$")
        assert hash2.startswith("pbkdf2_sha256$")

    def test_password_hash_comparison(self, password_service):
        """Test secure password hash comparison."""
        hash1 = "pbkdf2_sha256$salt$hash"
        hash2 = "pbkdf2_sha256$salt$hash"
        hash3 = "pbkdf2_sha256$different$hash"

        assert password_service._compare_password_hashes(hash1, hash2) is True
        assert password_service._compare_password_hashes(hash1, hash3) is False


class TestPasswordGeneration:
    """Test cases for password generation functionality."""

    def test_generate_secure_password_default(self):
        """Test default secure password generation."""
        password = generate_secure_password()

        assert len(password) >= 12
        assert any(c.isupper() for c in password)
        assert any(c.islower() for c in password)
        assert any(c.isdigit() for c in password)
        assert any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in password)

    def test_generate_secure_password_custom_length(self):
        """Test secure password generation with custom length."""
        custom_length = 20
        password = generate_secure_password(length=custom_length)

        assert len(password) == custom_length

    def test_generate_secure_password_custom_policy(self):
        """Test secure password generation with custom policy."""
        custom_policy = PasswordPolicyConfig(
            min_length=8,
            require_special_chars=False,
            require_digits=False
        )

        password = generate_secure_password(policy_config=custom_policy)

        assert len(password) >= 8

    def test_generate_secure_password_uniqueness(self):
        """Test that generated passwords are unique."""
        passwords = [generate_secure_password() for _ in range(10)]
        unique_passwords = set(passwords)

        assert len(unique_passwords) == 10  # All passwords should be unique


class TestPasswordModels:
    """Test cases for password-related models."""

    def test_password_requirement_model(self):
        """Test PasswordRequirement model."""
        requirement = PasswordRequirement(
            name="length",
            met=True,
            description="Password must be at least 12 characters",
            min_value=12,
            current_value=16
        )

        assert requirement.name == "length"
        assert requirement.met is True
        assert requirement.min_value == 12
        assert requirement.current_value == 16

    def test_password_strength_model(self):
        """Test PasswordStrength model."""
        strength = PasswordStrength(
            score=85,
            level=PasswordStrengthLevel.STRONG,
            entropy=75.5,
            crack_time_seconds=1000000,
            requirements_met=["length", "uppercase", "lowercase", "digits", "special_chars"],
            missing_requirements=[]
        )

        assert strength.score == 85
        assert strength.level == PasswordStrengthLevel.STRONG
        assert strength.entropy == 75.5
        assert len(strength.requirements_met) == 5

    def test_password_validation_result_model(self):
        """Test PasswordValidationResult model."""
        requirements = [
            PasswordRequirement(
                name="length",
                met=True,
                description="Password must be at least 12 characters"
            )
        ]

        strength = PasswordStrength(
            score=85,
            level=PasswordStrengthLevel.STRONG,
            entropy=75.5,
            crack_time_seconds=1000000,
            requirements_met=["length"],
            missing_requirements=[]
        )

        result = PasswordValidationResult(
            is_valid=True,
            score=85,
            strength=strength,
            requirements=requirements,
            errors=[],
            warnings=[],
            suggestions=[]
        )

        assert result.is_valid is True
        assert result.score == 85
        assert len(result.requirements) == 1

    def test_password_change_request_model(self):
        """Test PasswordChangeRequest model."""
        request = PasswordChangeRequest(
            new_password="NewSecureP@ssw0rd123!",
            confirm_password="NewSecureP@ssw0rd123!",
            student_id="SCH-2025-00001"
        )

        assert request.new_password == "NewSecureP@ssw0rd123!"
        assert request.confirm_password == "NewSecureP@ssw0rd123!"
        assert request.student_id == "SCH-2025-00001"

    def test_password_change_request_validation_error(self):
        """Test PasswordChangeRequest validation error."""
        with pytest.raises(ValueError, match="Passwords do not match"):
            PasswordChangeRequest(
                new_password="Password1!",
                confirm_password="Password2!",
                student_id="SCH-2025-00001"
            )

    def test_password_history_entry_model(self):
        """Test PasswordHistoryEntry model."""
        entry = PasswordHistoryEntry(
            student_id="SCH-2025-00001",
            password_hash="hashed_password",
            is_default_password=True,
            change_reason="Initial password setup"
        )

        assert entry.student_id == "SCH-2025-00001"
        assert entry.password_hash == "hashed_password"
        assert entry.is_default_password is True
        assert entry.change_reason == "Initial password setup"

    def test_password_policy_config_model(self):
        """Test PasswordPolicyConfig model."""
        config = PasswordPolicyConfig(
            min_length=16,
            require_uppercase=True,
            require_lowercase=True,
            require_digits=True,
            require_special_chars=True,
            min_entropy=60.0,
            password_history_count=10
        )

        assert config.min_length == 16
        assert config.require_uppercase is True
        assert config.min_entropy == 60.0
        assert config.password_history_count == 10

    def test_password_security_event_model(self):
        """Test PasswordSecurityEvent model."""
        event = PasswordSecurityEvent(
            student_id="SCH-2025-00001",
            event_type="password_change",
            event_description="Student changed password",
            ip_address="192.168.1.1",
            user_agent="Mozilla/5.0...",
            success=True
        )

        assert event.student_id == "SCH-2025-00001"
        assert event.event_type == "password_change"
        assert event.success is True


# Helper function for mocking async iteration
async def async_iter(items):
    """Helper to create async iterator from list."""
    for item in items:
        yield item


# Integration tests
class TestPasswordValidationIntegration:
    """Integration tests for the complete password validation system."""

    def test_end_to_end_password_validation(self):
        """Test complete password validation workflow."""
        # Create custom policy
        policy = PasswordPolicyConfig(
            min_length=12,
            require_uppercase=True,
            require_lowercase=True,
            require_digits=True,
            require_special_chars=True
        )

        # Create validator
        validator = PasswordValidator(policy)

        # Create student for context
        student = Student(
            id="1",
            student_id="SCH-2025-00001",
            first_name="John",
            grandfather_name="Doe",
            created_at=datetime.utcnow()
        )

        # Create default password detector
        detector = DefaultPasswordDetector()

        # Test default password
        default_password = "john.doe321"
        validation_result = validator.validate_password(default_password)
        is_default = detector.is_default_student_password(default_password, student)

        assert validation_result.is_valid is False  # Should fail validation
        assert is_default is True  # Should be detected as default

        # Test secure password
        secure_password = "MySecureP@ssw0rd123!"
        validation_result = validator.validate_password(secure_password)
        is_default = detector.is_default_student_password(secure_password, student)

        assert validation_result.is_valid is True  # Should pass validation
        assert is_default is False  # Should not be default

    def test_password_policy_enforcement(self):
        """Test that password policies are properly enforced."""
        # Test strict policy
        strict_policy = PasswordPolicyConfig(
            min_length=16,
            require_uppercase=True,
            require_lowercase=True,
            require_digits=True,
            require_special_chars=True,
            min_entropy=70.0
        )

        validator = PasswordValidator(strict_policy)

        # Test password that meets basic but not strict requirements
        password = "MyPass123!"
        result = validator.validate_password(password)

        assert result.is_valid is False
        assert any("length" in error.lower() for error in result.errors)

        # Test password that meets strict requirements
        strong_password = "MyVerySecureP@ssw0rd123!"
        result = validator.validate_password(strong_password)

        assert result.is_valid is True
        assert result.score >= 80

    def test_password_strength_assessment_accuracy(self):
        """Test accuracy of password strength assessment."""
        validator = PasswordValidator()

        # Test cases with expected strength levels
        test_cases = [
            ("password", PasswordStrengthLevel.WEAK),
            ("Password1", PasswordStrengthLevel.FAIR),
            ("Password123!", PasswordStrengthLevel.GOOD),
            ("MySecureP@ssw0rd123!", PasswordStrengthLevel.STRONG)
        ]

        for password, expected_level in test_cases:
            result = validator.validate_password(password)
            assert result.strength.level == expected_level


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])