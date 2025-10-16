"""
Integration tests for payment endpoints.
Tests the complete payment creation flow with different payment methods.
"""

import pytest
import json
from fastapi.testclient import TestClient
from unittest.mock import patch, Mock
from app.main import app
from app.models.payment import BankTransferDetails, MobilePaymentDetails


class TestPaymentsAPIIntegration:
    """Integration tests for payment API endpoints."""

    def setup_method(self):
        """Set up test client and mock data."""
        self.client = TestClient(app)

        # Mock authentication token
        self.auth_headers = {"Authorization": "Bearer mock_test_token"}

        # Mock user data
        self.mock_user = {
            "id": "test_user_id",
            "email": "test@example.com",
            "role": "admin"
        }

        # Mock student data
        self.mock_student = {
            "id": "test_student_id",
            "first_name": "John",
            "last_name": "Doe",
            "grade_level": "10"
        }

        # Mock fee structure
        self.mock_fee = {
            "id": "test_fee_id",
            "name": "Tuition Fee",
            "amount": 5000,
            "due_date": "2024-12-31"
        }

    @patch('app.core.security.verify_token')
    @patch('app.services.payment_service.PaymentService.create_payment')
    def test_create_bank_transfer_payment_success(self, mock_create_payment, mock_verify_token):
        """Test successful bank transfer payment creation."""
        # Setup mocks
        mock_verify_token.return_value = self.mock_user
        mock_create_payment.return_value = {
            "id": "payment_123",
            "student_id": "test_student_id",
            "fee_id": "test_fee_id",
            "amount": 5000,
            "payment_method": "bank_transfer",
            "bank_details": {
                "bank_name": "Commercial Bank of Ethiopia",
                "transaction_number": "TXN123456789",
                "bank_code": "001"
            },
            "status": "pending",
            "created_at": "2024-01-01T00:00:00Z"
        }

        # Test data
        payment_data = {
            "student_id": "test_student_id",
            "fee_id": "test_fee_id",
            "amount": 5000,
            "payment_method": "bank_transfer",
            "bank_details": {
                "bank_name": "Commercial Bank of Ethiopia",
                "transaction_number": "TXN123456789",
                "bank_code": "001"
            }
        }

        # Make request
        response = self.client.post(
            "/api/payments/extended",
            json=payment_data,
            headers=self.auth_headers
        )

        # Assertions
        assert response.status_code == 201
        data = response.json()
        assert data["payment_method"] == "bank_transfer"
        assert data["bank_details"]["bank_name"] == "Commercial Bank of Ethiopia"
        assert data["bank_details"]["transaction_number"] == "TXN123456789"
        mock_create_payment.assert_called_once()

    @patch('app.core.security.verify_token')
    @patch('app.services.payment_service.PaymentService.create_payment')
    def test_create_mobile_payment_success(self, mock_create_payment, mock_verify_token):
        """Test successful mobile payment creation."""
        # Setup mocks
        mock_verify_token.return_value = self.mock_user
        mock_create_payment.return_value = {
            "id": "payment_456",
            "student_id": "test_student_id",
            "fee_id": "test_fee_id",
            "amount": 2500,
            "payment_method": "mobile_payment",
            "mobile_details": {
                "transaction_id": "MP987654321"
            },
            "status": "pending",
            "created_at": "2024-01-01T00:00:00Z"
        }

        # Test data
        payment_data = {
            "student_id": "test_student_id",
            "fee_id": "test_fee_id",
            "amount": 2500,
            "payment_method": "mobile_payment",
            "mobile_details": {
                "transaction_id": "MP987654321"
            }
        }

        # Make request
        response = self.client.post(
            "/api/payments/extended",
            json=payment_data,
            headers=self.auth_headers
        )

        # Assertions
        assert response.status_code == 201
        data = response.json()
        assert data["payment_method"] == "mobile_payment"
        assert data["mobile_details"]["transaction_id"] == "MP987654321"
        mock_create_payment.assert_called_once()

    @patch('app.core.security.verify_token')
    def test_create_bank_transfer_validation_failure(self, mock_verify_token):
        """Test bank transfer payment creation with validation errors."""
        mock_verify_token.return_value = self.mock_user

        # Test data with missing required fields
        payment_data = {
            "student_id": "test_student_id",
            "fee_id": "test_fee_id",
            "amount": 5000,
            "payment_method": "bank_transfer",
            "bank_details": {
                "bank_name": "C",  # Too short
                # Missing transaction_number
            }
        }

        # Make request
        response = self.client.post(
            "/api/payments/extended",
            json=payment_data,
            headers=self.auth_headers
        )

        # Assertions
        assert response.status_code == 422
        errors = response.json()["detail"]
        assert any("bank_name" in str(error).lower() for error in errors)
        assert any("transaction_number" in str(error).lower() for error in errors)

    @patch('app.core.security.verify_token')
    def test_create_mobile_payment_validation_failure(self, mock_verify_token):
        """Test mobile payment creation with validation errors."""
        mock_verify_token.return_value = self.mock_user

        # Test data with missing required fields
        payment_data = {
            "student_id": "test_student_id",
            "fee_id": "test_fee_id",
            "amount": 2500,
            "payment_method": "mobile_payment",
            "mobile_details": {
                "transaction_id": "TX"  # Too short
            }
        }

        # Make request
        response = self.client.post(
            "/api/payments/extended",
            json=payment_data,
            headers=self.auth_headers
        )

        # Assertions
        assert response.status_code == 422
        errors = response.json()["detail"]
        assert any("transaction_id" in str(error).lower() for error in errors)

    @patch('app.core.security.verify_token')
    def test_unauthorized_access(self, mock_verify_token):
        """Test that unauthorized requests are rejected."""
        mock_verify_token.return_value = None  # No valid user

        payment_data = {
            "student_id": "test_student_id",
            "fee_id": "test_fee_id",
            "amount": 5000,
            "payment_method": "cash"
        }

        response = self.client.post(
            "/api/payments/extended",
            json=payment_data,
            headers=self.auth_headers
        )

        assert response.status_code == 401

    @patch('app.core.security.verify_token')
    @patch('app.services.file_upload_service.upload_file')
    def test_file_upload_success(self, mock_upload_file, mock_verify_token):
        """Test successful file upload for payment screenshots."""
        mock_verify_token.return_value = self.mock_user
        mock_upload_file.return_value = "https://example.com/screenshot.jpg"

        # Mock file data
        files = {"file": ("test_screenshot.jpg", b"fake image data", "image/jpeg")}

        response = self.client.post(
            "/api/payments/upload-screenshot",
            files=files,
            headers=self.auth_headers
        )

        assert response.status_code == 200
        data = response.json()
        assert "url" in data
        assert data["url"] == "https://example.com/screenshot.jpg"

    @patch('app.core.security.verify_token')
    def test_file_upload_invalid_file_type(self, mock_verify_token):
        """Test file upload rejection for invalid file types."""
        mock_verify_token.return_value = self.mock_user

        # Mock invalid file data
        files = {"file": ("test_file.txt", b"fake text data", "text/plain")}

        response = self.client.post(
            "/api/payments/upload-screenshot",
            files=files,
            headers=self.auth_headers
        )

        assert response.status_code == 400
        assert "invalid file type" in response.json()["detail"].lower()

    @patch('app.core.security.verify_token')
    def test_file_upload_too_large(self, mock_verify_token):
        """Test file upload rejection for oversized files."""
        mock_verify_token.return_value = self.mock_user

        # Mock large file data (over 5MB)
        large_data = b"x" * (6 * 1024 * 1024)  # 6MB
        files = {"file": ("large_image.jpg", large_data, "image/jpeg")}

        response = self.client.post(
            "/api/payments/upload-screenshot",
            files=files,
            headers=self.auth_headers
        )

        assert response.status_code == 400
        assert "too large" in response.json()["detail"].lower()

    @patch('app.core.security.verify_token')
    @patch('app.services.payment_service.PaymentService.get_payments')
    def test_get_payments_with_method_filter(self, mock_get_payments, mock_verify_token):
        """Test retrieving payments with payment method filter."""
        mock_verify_token.return_value = self.mock_user
        mock_get_payments.return_value = [
            {
                "id": "payment_1",
                "payment_method": "bank_transfer",
                "amount": 5000,
                "status": "completed"
            },
            {
                "id": "payment_2",
                "payment_method": "mobile_payment",
                "amount": 2500,
                "status": "pending"
            }
        ]

        response = self.client.get(
            "/api/payments?payment_method=bank_transfer",
            headers=self.auth_headers
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        mock_get_payments.assert_called_with(
            limit=50,
            offset=0,
            payment_method="bank_transfer",
            student_id=None,
            status=None
        )

    @patch('app.core.security.verify_token')
    @patch('app.services.payment_service.PaymentService.get_payment_by_id')
    def test_get_payment_by_id_with_method_details(self, mock_get_payment, mock_verify_token):
        """Test retrieving a specific payment with method-specific details."""
        mock_verify_token.return_value = self.mock_user
        mock_get_payment.return_value = {
            "id": "payment_123",
            "payment_method": "bank_transfer",
            "amount": 5000,
            "bank_details": {
                "bank_name": "Commercial Bank of Ethiopia",
                "transaction_number": "TXN123456789",
                "bank_code": "001"
            },
            "status": "completed"
        }

        response = self.client.get(
            "/api/payments/payment_123",
            headers=self.auth_headers
        )

        assert response.status_code == 200
        data = response.json()
        assert data["payment_method"] == "bank_transfer"
        assert "bank_details" in data
        assert data["bank_details"]["bank_name"] == "Commercial Bank of Ethiopia"


class TestPaymentsAPIErrorHandling:
    """Test error handling in payment endpoints."""

    def setup_method(self):
        """Set up test client."""
        self.client = TestClient(app)
        self.auth_headers = {"Authorization": "Bearer mock_test_token"}

    @patch('app.core.security.verify_token')
    def test_invalid_payment_method(self, mock_verify_token):
        """Test handling of unsupported payment methods."""
        mock_verify_token.return_value = {"id": "test_user", "role": "admin"}

        payment_data = {
            "student_id": "test_student_id",
            "fee_id": "test_fee_id",
            "amount": 5000,
            "payment_method": "cryptocurrency",  # Unsupported method
        }

        response = self.client.post(
            "/api/payments/extended",
            json=payment_data,
            headers=self.auth_headers
        )

        assert response.status_code == 422

    @patch('app.core.security.verify_token')
    def test_missing_required_fields(self, mock_verify_token):
        """Test handling of missing required fields."""
        mock_verify_token.return_value = {"id": "test_user", "role": "admin"}

        payment_data = {
            "payment_method": "bank_transfer",
            # Missing student_id, fee_id, amount
        }

        response = self.client.post(
            "/api/payments/extended",
            json=payment_data,
            headers=self.auth_headers
        )

        assert response.status_code == 422
        errors = response.json()["detail"]
        field_names = [error["loc"][0] for error in errors if isinstance(error, dict) and "loc" in error]
        assert "student_id" in field_names
        assert "fee_id" in field_names
        assert "amount" in field_names

    @patch('app.core.security.verify_token')
    def test_negative_amount_validation(self, mock_verify_token):
        """Test validation of negative payment amounts."""
        mock_verify_token.return_value = {"id": "test_user", "role": "admin"}

        payment_data = {
            "student_id": "test_student_id",
            "fee_id": "test_fee_id",
            "amount": -1000,  # Negative amount
            "payment_method": "cash"
        }

        response = self.client.post(
            "/api/payments/extended",
            json=payment_data,
            headers=self.auth_headers
        )

        assert response.status_code == 422


if __name__ == "__main__":
    pytest.main([__file__])