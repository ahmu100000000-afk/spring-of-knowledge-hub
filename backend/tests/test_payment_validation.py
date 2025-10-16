"""
Payment validation unit tests for the extended payment system.
Tests conditional validation logic for different payment methods.
"""

import pytest
from app.utils.payment_validation import validate_payment_method_details


class TestBankTransferValidation:
    """Test bank transfer validation logic."""

    def test_valid_bank_transfer(self):
        """Test validation with complete valid bank transfer details."""
        is_valid, error = validate_payment_method_details(
            payment_method="bank_transfer",
            bank_details={
                "bank_name": "Commercial Bank of Ethiopia",
                "transaction_number": "TXN123456789",
                "bank_code": "001"
            }
        )
        assert is_valid is True
        assert error == ""

    def test_minimal_valid_bank_transfer(self):
        """Test validation with minimal required bank transfer details."""
        is_valid, error = validate_payment_method_details(
            payment_method="bank_transfer",
            bank_details={
                "bank_name": "CB",
                "transaction_number": "TXN123"
            }
        )
        assert is_valid is True
        assert error == ""

    def test_missing_bank_name(self):
        """Test validation failure when bank name is missing."""
        is_valid, error = validate_payment_method_details(
            payment_method="bank_transfer",
            bank_details={
                "transaction_number": "TXN123456789"
            }
        )
        assert is_valid is False
        assert "bank_name" in error.lower()

    def test_missing_transaction_number(self):
        """Test validation failure when transaction number is missing."""
        is_valid, error = validate_payment_method_details(
            payment_method="bank_transfer",
            bank_details={
                "bank_name": "Commercial Bank of Ethiopia"
            }
        )
        assert is_valid is False
        assert "transaction_number" in error.lower()

    def test_short_bank_name(self):
        """Test validation failure with too short bank name."""
        is_valid, error = validate_payment_method_details(
            payment_method="bank_transfer",
            bank_details={
                "bank_name": "C",  # Less than 2 characters
                "transaction_number": "TXN123456789"
            }
        )
        assert is_valid is False
        assert "at least 2 characters" in error.lower()

    def test_short_transaction_number(self):
        """Test validation failure with too short transaction number."""
        is_valid, error = validate_payment_method_details(
            payment_method="bank_transfer",
            bank_details={
                "bank_name": "Commercial Bank of Ethiopia",
                "transaction_number": "TX"  # Less than 3 characters
            }
        )
        assert is_valid is False
        assert "at least 3 characters" in error.lower()

    def test_empty_bank_details(self):
        """Test validation failure with empty bank details."""
        is_valid, error = validate_payment_method_details(
            payment_method="bank_transfer",
            bank_details={}
        )
        assert is_valid is False
        assert len(error) > 0


class TestMobilePaymentValidation:
    """Test mobile/online payment validation logic."""

    def test_valid_mobile_payment(self):
        """Test validation with valid mobile payment details."""
        is_valid, error = validate_payment_method_details(
            payment_method="mobile_payment",
            mobile_details={
                "transaction_id": "MP987654321"
            }
        )
        assert is_valid is True
        assert error == ""

    def test_valid_online_payment(self):
        """Test validation with valid online payment details."""
        is_valid, error = validate_payment_method_details(
            payment_method="online_payment",
            mobile_details={
                "transaction_id": "PAY987654321"
            }
        )
        assert is_valid is True
        assert error == ""

    def test_missing_transaction_id(self):
        """Test validation failure when transaction ID is missing."""
        is_valid, error = validate_payment_method_details(
            payment_method="mobile_payment",
            mobile_details={}
        )
        assert is_valid is False
        assert "transaction_id" in error.lower()

    def test_short_transaction_id(self):
        """Test validation failure with too short transaction ID."""
        is_valid, error = validate_payment_method_details(
            payment_method="mobile_payment",
            mobile_details={
                "transaction_id": "TX"  # Less than 3 characters
            }
        )
        assert is_valid is False
        assert "at least 3 characters" in error.lower()

    def test_empty_mobile_details(self):
        """Test validation failure with empty mobile details."""
        is_valid, error = validate_payment_method_details(
            payment_method="mobile_payment",
            mobile_details={}
        )
        assert is_valid is False
        assert len(error) > 0


class TestLegacyPaymentMethods:
    """Test backward compatibility with legacy payment methods."""

    def test_cash_payment_validation(self):
        """Test that cash payments pass validation without additional details."""
        is_valid, error = validate_payment_method_details(
            payment_method="cash"
        )
        assert is_valid is True
        assert error == ""

    def test_check_payment_validation(self):
        """Test that check payments pass validation without additional details."""
        is_valid, error = validate_payment_method_details(
            payment_method="check"
        )
        assert is_valid is True
        assert error == ""

    def test_unknown_payment_method(self):
        """Test validation failure for unknown payment methods."""
        is_valid, error = validate_payment_method_details(
            payment_method="cryptocurrency"
        )
        assert is_valid is False
        assert "not supported" in error.lower()


class TestValidationEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_very_long_bank_name(self):
        """Test validation with very long bank name."""
        is_valid, error = validate_payment_method_details(
            payment_method="bank_transfer",
            bank_details={
                "bank_name": "A" * 100,  # Very long name
                "transaction_number": "TXN123456789"
            }
        )
        assert is_valid is True  # Should still be valid
        assert error == ""

    def test_very_long_transaction_numbers(self):
        """Test validation with very long transaction numbers."""
        is_valid, error = validate_payment_method_details(
            payment_method="bank_transfer",
            bank_details={
                "bank_name": "Test Bank",
                "transaction_number": "A" * 50
            }
        )
        assert is_valid is True  # Should still be valid
        assert error == ""

    def test_special_characters_in_bank_name(self):
        """Test validation with special characters in bank name."""
        is_valid, error = validate_payment_method_details(
            payment_method="bank_transfer",
            bank_details={
                "bank_name": "Bank & Trust Co. (International)",
                "transaction_number": "TXN123456789"
            }
        )
        assert is_valid is True
        assert error == ""

    def test_alphanumeric_transaction_ids(self):
        """Test validation with alphanumeric transaction IDs."""
        is_valid, error = validate_payment_method_details(
            payment_method="mobile_payment",
            mobile_details={
                "transaction_id": "ABC123XYZ789"
            }
        )
        assert is_valid is True
        assert error == ""


class TestValidationMessages:
    """Test validation error messages are descriptive."""

    def test_descriptive_error_messages(self):
        """Test that error messages are descriptive and helpful."""
        is_valid, error = validate_payment_method_details(
            payment_method="bank_transfer",
            bank_details={
                "bank_name": "",  # Empty
                "transaction_number": "TX"  # Too short
            }
        )
        assert is_valid is False
        assert "bank_name" in error.lower()
        assert "transaction_number" in error.lower()
        assert "at least" in error.lower()


if __name__ == "__main__":
    pytest.main([__file__])