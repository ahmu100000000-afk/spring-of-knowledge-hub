#!/usr/bin/env python3
"""
Test script to verify the new OTP email template
"""
import asyncio
import sys
import os

# Add the current directory to Python path to import app modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.utils.otp_service import OTPEmailService

async def test_email_template():
    """Test the new email template with sample data"""

    print("🧪 Testing New OTP Email Template")
    print("=" * 50)

    # Initialize the email service
    email_service = OTPEmailService()

    # Check configuration
    is_valid, message = email_service._validate_config()
    print(f"📧 Gmail SMTP Configuration: {'✅ Valid' if is_valid else '❌ Invalid'}")
    if not is_valid:
        print(f"   Error: {message}")
        print("   Please set GMAIL_EMAIL and GMAIL_APP_PASSWORD environment variables")
        return False

    # Test data
    test_email = input("📧 Enter your email address to test OTP (or press Enter to skip): ").strip()

    if not test_email:
        print("⏭️  Skipping email test (no email provided)")
        return True

    test_name = input("👤 Enter your name (or press Enter for default): ").strip() or "Test User"

    # Generate test OTP
    from app.models.otp import OTPService
    test_otp = OTPService.generate_otp_code()

    print(f"\n🔢 Generated Test OTP: {test_otp}")
    print(f"📤 Sending test email to: {test_email}")
    print(f"👤 Recipient Name: {test_name}")

    # Send test email
    success, result_message = email_service.send_otp_email(
        recipient_email=test_email,
        otp_code=test_otp,
        user_name=test_name
    )

    if success:
        print("✅ Email sent successfully!")
        print(f"   Check your inbox for: {test_email}")
        print(f"   Subject: 'Your Spring of Knowledge Academy - Account Setup'")
        print(f"   The email should contain:")
        print(f"   - Professional HTML design with Spring of Knowledge Academy branding")
        print(f"   - Your personalized greeting: 'Welcome to Spring of Knowledge Academy, {test_name}!'")
        print(f"   - OTP code: {test_otp}")
        print(f"   - Verify Account button pointing to: http://localhost:8080/auth/otp-verification?email={test_email}")
        print(f"   - Security note and footer with Dablie Tech branding")
        return True
    else:
        print(f"❌ Failed to send email: {result_message}")
        return False

def main():
    """Main function to run the test"""
    print("🚀 Spring of Knowledge Academy - Email Template Test")
    print("This script will test the new professional OTP email template")
    print()

    try:
        # Run the test
        result = asyncio.run(test_email_template())

        if result:
            print("\n🎉 Test completed successfully!")
            print("If you received the email, the new template is working correctly.")
        else:
            print("\n❌ Test failed. Please check the error messages above.")

    except KeyboardInterrupt:
        print("\n⏹️  Test cancelled by user")
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()