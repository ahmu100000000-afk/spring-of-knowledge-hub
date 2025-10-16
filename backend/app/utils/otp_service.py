"""
OTP Service for handling one-time password generation, email sending, and verification
"""
import os
import smtplib
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional, Dict, Any
import ssl
import secrets
from bson import ObjectId

from ..models.otp import OTP, OTPService as OTPModelService, OTPVerificationResponse
from ..db import db

# Environment variables for Gmail SMTP
GMAIL_SMTP_SERVER = os.getenv("GMAIL_SMTP_SERVER", "smtp.gmail.com")
GMAIL_SMTP_PORT = int(os.getenv("GMAIL_SMTP_PORT", "587"))
GMAIL_EMAIL = os.getenv("GMAIL_EMAIL", "")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "")

# OTP expiration time (5 minutes)
OTP_EXPIRE_MINUTES = int(os.getenv("OTP_EXPIRE_MINUTES", "5"))

class OTPEmailService:
    """Service for sending OTP emails via Gmail SMTP"""

    def __init__(self):
        self.smtp_server = GMAIL_SMTP_SERVER
        self.smtp_port = GMAIL_SMTP_PORT
        self.email = GMAIL_EMAIL
        self.app_password = GMAIL_APP_PASSWORD

    def _validate_config(self) -> tuple[bool, str]:
        """Validate Gmail SMTP configuration"""
        if not self.email:
            return False, "GMAIL_EMAIL environment variable is not configured"
        if not self.app_password:
            return False, "GMAIL_APP_PASSWORD environment variable is not configured"
        return True, "Configuration valid"

    def send_otp_email(self, recipient_email: str, otp_code: str, user_name: str = None) -> tuple[bool, str]:
        """
        Send OTP code via Gmail SMTP

        Args:
            recipient_email: User's email address
            otp_code: 6-digit OTP code
            user_name: Optional user's name for personalization

        Returns:
            Tuple of (success: bool, message: str)
        """
        # Validate configuration
        is_valid, message = self._validate_config()
        if not is_valid:
            return False, message

        try:
            # Create email message
            message = MIMEMultipart("alternative")
            message["Subject"] = "Your Spring of Knowledge Academy - OTP Verification Code"
            message["From"] = f"Spring of Knowledge Academy <{self.email}>"
            message["To"] = recipient_email

            # Personalize greeting
            user_display_name = user_name if user_name else "User"

            # Create verification URL (you can customize this based on your frontend)
            cta_url = os.getenv("FRONTEND_URL", "http://localhost:8080") + "/auth"

            # Create HTML and plain text versions with inline CSS for email compatibility
            html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta content="width=device-width, initial-scale=1.0" name="viewport"/>
<title>Spring of Knowledge Academy - OTP Verification</title>
</head>
<body style="margin: 0; padding: 0; background-color: #F0F0F0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color: #F0F0F0; padding: 20px 0;">
    <tr>
        <td align="center">
            <table width="600" cellpadding="0" cellspacing="0" border="0" style="max-width: 600px; background-color: #FFFFFF; border-radius: 12px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); overflow: hidden;">
                <!-- Header with gradient -->
                <tr>
                    <td style="background: linear-gradient(135deg, #008080 0%, #00008B 100%); padding: 40px 20px; text-align: center;">
                        <table width="100%" cellpadding="0" cellspacing="0" border="0">
                            <tr>
                                <td align="center">
                                    <div style="background-color: rgba(255,255,255,0.2); border-radius: 8px; padding: 12px 24px; display: inline-block; margin-bottom: 24px;">
                                        <p style="margin: 0; color: #FFFFFF; font-size: 12px; font-weight: 600;">Spring of Knowledge Academy</p>
                                    </div>
                                </td>
                            </tr>
                            <tr>
                                <td align="center">
                                    <h1 style="margin: 0 0 8px 0; color: #FFFFFF; font-size: 28px; font-weight: bold;">Welcome to Spring of Knowledge Academy, {user_display_name}!</h1>
                                    <p style="margin: 0; color: #87CEEB; font-size: 16px;">Please follow the instructions below to complete your setup.</p>
                                </td>
                            </tr>
                        </table>
                    </td>
                </tr>

                <!-- Main Content -->
                <tr>
                    <td style="padding: 40px 20px;">
                        <table width="100%" cellpadding="0" cellspacing="0" border="0">
                            <!-- OTP Section -->
                            <tr>
                                <td align="center">
                                    <h2 style="margin: 0 0 20px 0; color: #36454F; font-size: 20px; font-weight: 600;">Your One-Time Password (OTP)</h2>
                                </td>
                            </tr>
                            <tr>
                                <td align="center">
                                    <div style="background-color: #F0F0F0; border: 1px solid #e5e7eb; border-radius: 8px; padding: 16px 24px; display: inline-block;">
                                        <p style="margin: 0; color: #FFC300; font-size: 36px; font-weight: bold; letter-spacing: 8px;">{otp_code}</p>
                                    </div>
                                </td>
                            </tr>
                            <tr>
                                <td align="center" style="padding-top: 16px;">
                                    <p style="margin: 0; color: #6b7280; font-size: 14px;">This OTP is valid for 5 minutes. Do not share it with anyone.</p>
                                </td>
                            </tr>

                            <!-- CTA Button -->
                            <tr>
                                <td align="center" style="padding-top: 32px;">
                                    <a href="{cta_url}" style="display: inline-block; background-color: #87CEEB; color: #36454F; font-weight: bold; font-size: 16px; text-decoration: none; padding: 12px 32px; border-radius: 50px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        Verify Account
                                    </a>
                                </td>
                            </tr>

                            <!-- Divider -->
                            <tr>
                                <td style="padding: 40px 0;">
                                    <hr style="border: none; border-top: 1px solid #e5e7eb; margin: 0;" />
                                </td>
                            </tr>

                            <!-- Security Note -->
                            <tr>
                                <td align="center">
                                    <h3 style="margin: 0 0 8px 0; color: #36454F; font-size: 18px; font-weight: 600;">Security Note</h3>
                                    <p style="margin: 0; color: #6b7280; font-size: 14px; line-height: 1.6; max-width: 500px;">
                                        This is an automated message. If you did not request this account setup, please disregard this email or contact our support team immediately if you have any concerns. Always ensure you are on our official website before entering your credentials.
                                    </p>
                                </td>
                            </tr>
                        </table>
                    </td>
                </tr>

                <!-- Footer -->
                <tr>
                    <td style="background-color: #F0F0F0; padding: 24px 20px; text-align: center; border-top: 1px solid #e5e7eb;">
                        <p style="margin: 0 0 4px 0; color: rgba(54, 69, 79, 0.7); font-size: 12px;">© Dablie Tech 2025. All rights reserved.</p>
                        <p style="margin: 0; color: rgba(54, 69, 79, 0.7); font-size: 12px;">Sarbet, Addis Ababa, Ethiopia</p>
                    </td>
                </tr>
            </table>
        </td>
    </tr>
</table>
</body>
</html>"""

            plain_text_content = f"""
Spring of Knowledge Academy - OTP Verification

Welcome to Spring of Knowledge Academy, {user_display_name}!

Your One-Time Password (OTP): {otp_code}

This OTP is valid for 5 minutes. Do not share it with anyone.

To verify your account, visit: {cta_url}

Security Note:
This is an automated message. If you did not request this account setup, please
disregard this email or contact our support team immediately if you have any concerns.
Always ensure you are on our official website before entering your credentials.

© Dablie Tech 2025. All rights reserved.
Sarbet, Addis Ababa, Ethiopia
            """

            # Attach both plain text and HTML versions
            part1 = MIMEText(plain_text_content, "plain")
            part2 = MIMEText(html_content, "html")
            message.attach(part1)
            message.attach(part2)

            # Create SMTP session and send email
            context = ssl.create_default_context()
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls(context=context)
                server.login(self.email, self.app_password)
                server.sendmail(self.email, recipient_email, message.as_string())

            return True, "OTP email sent successfully"

        except Exception as e:
            return False, f"Failed to send OTP email: {str(e)}"

class OTPService:
    """Main OTP service for managing OTP lifecycle"""

    def __init__(self):
        self.email_service = OTPEmailService()

    async def generate_and_send_otp(
        self,
        email: str,
        purpose: str = "login",
        user_name: str = None
    ) -> tuple[bool, str, Optional[str]]:
        """
        Generate and send OTP code

        Args:
            email: User's email address
            purpose: Purpose of OTP (login, password_reset, etc.)
            user_name: Optional user's name for email personalization

        Returns:
            Tuple of (success: bool, message: str, otp_id: Optional[str])
        """
        try:
            # Generate secure OTP code
            otp_code = OTPModelService.generate_otp_code()

            # Hash the OTP code
            hashed_code = OTPModelService.hash_otp_code(otp_code)

            # Calculate expiration time
            expires_at = datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRE_MINUTES)

            # Create OTP document
            otp_collection = db["otps"]

            # Delete any existing OTP for this email and purpose
            await otp_collection.delete_many({
                "email": email.lower(),
                "purpose": purpose,
                "is_verified": False
            })

            # Insert new OTP
            otp_doc = {
                "email": email.lower(),
                "hashed_code": hashed_code,
                "expires_at": expires_at,
                "attempts": 0,
                "max_attempts": 3,
                "is_verified": False,
                "purpose": purpose,
                "created_at": datetime.now(timezone.utc)
            }

            result = await otp_collection.insert_one(otp_doc)
            otp_id = str(result.inserted_id)

            # Send OTP email
            email_success, email_message = self.email_service.send_otp_email(
                recipient_email=email,
                otp_code=otp_code,
                user_name=user_name
            )

            if not email_success:
                # Delete OTP if email failed to send
                await otp_collection.delete_one({"_id": result.inserted_id})
                return False, f"Failed to send OTP email: {email_message}", None

            return True, "OTP generated and sent successfully", otp_id

        except Exception as e:
            return False, f"Failed to generate OTP: {str(e)}", None

    async def verify_otp(
        self,
        email: str,
        code: str,
        purpose: str = "login"
    ) -> OTPVerificationResponse:
        """
        Verify OTP code

        Args:
            email: User's email address
            code: OTP code to verify
            purpose: Purpose of OTP

        Returns:
            OTPVerificationResponse object
        """
        try:
            otp_collection = db["otps"]

            # Find unverified OTP for this email and purpose
            otp_doc = await otp_collection.find_one({
                "email": email.lower(),
                "purpose": purpose,
                "is_verified": False
            })

            if not otp_doc:
                return OTPVerificationResponse(
                    success=False,
                    message="No active OTP found for this email. Please request a new OTP.",
                    requires_otp=True
                )

            # Check if OTP has expired
            if OTPModelService.is_expired(otp_doc["expires_at"]):
                # Delete expired OTP
                await otp_collection.delete_one({"_id": otp_doc["_id"]})
                return OTPVerificationResponse(
                    success=False,
                    message="OTP has expired. Please request a new OTP.",
                    requires_otp=True
                )

            # Check if maximum attempts exceeded
            if OTPModelService.is_max_attempts_exceeded(
                otp_doc["attempts"],
                otp_doc["max_attempts"]
            ):
                # Delete OTP after max attempts
                await otp_collection.delete_one({"_id": otp_doc["_id"]})
                return OTPVerificationResponse(
                    success=False,
                    message="Maximum verification attempts exceeded. Please request a new OTP.",
                    requires_otp=True
                )

            # Increment attempt counter
            await otp_collection.update_one(
                {"_id": otp_doc["_id"]},
                {"$inc": {"attempts": 1}}
            )

            # Verify the OTP code
            is_valid = OTPModelService.verify_otp_hash(
                code,
                otp_doc["hashed_code"]
            )

            if not is_valid:
                remaining_attempts = otp_doc["max_attempts"] - (otp_doc["attempts"] + 1)
                return OTPVerificationResponse(
                    success=False,
                    message=f"Invalid OTP code. {remaining_attempts} attempts remaining.",
                    requires_otp=True
                )

            # Mark OTP as verified
            await otp_collection.update_one(
                {"_id": otp_doc["_id"]},
                {
                    "$set": {"is_verified": True},
                    "$unset": {"hashed_code": ""}  # Remove hashed code after successful verification
                }
            )

            return OTPVerificationResponse(
                success=True,
                message="OTP verified successfully!",
                requires_otp=False
            )

        except Exception as e:
            return OTPVerificationResponse(
                success=False,
                message=f"OTP verification failed: {str(e)}",
                requires_otp=True
            )

    async def cleanup_expired_otps(self) -> int:
        """
        Clean up expired and old OTPs

        Returns:
            Number of cleaned up OTPs
        """
        try:
            otp_collection = db["otps"]

            # Delete expired OTPs and OTPs older than 24 hours
            cutoff_time = datetime.now(timezone.utc) - timedelta(hours=24)

            result = await otp_collection.delete_many({
                "$or": [
                    {"expires_at": {"$lt": datetime.now(timezone.utc)}},
                    {"created_at": {"$lt": cutoff_time}}
                ]
            })

            return result.deleted_count

        except Exception as e:
            print(f"Error cleaning up expired OTPs: {str(e)}")
            return 0

# Singleton instance
otp_service = OTPService()