#!/usr/bin/env python3
"""
Create a valid JWT token for testing
"""
import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.utils.auth import create_access_token, SECRET_KEY, decode_access_token

async def create_test_token():
    """Create a valid JWT token for testing"""

    user_id = "68dc0e177ca20f5710c7ec83"  # superadmin user

    token_data = {
        "sub": user_id,
        "email": "superadmin@springofknowledge.edu",
        "role": "superadmin",
        "branch_id": None,
        "full_name": "Super Administrator"
    }

    token = create_access_token(data=token_data)
    print(f"✅ Created valid JWT token:")
    print(f"Token: {token}")
    print(f"Secret Key: {SECRET_KEY}")

    # Verify we can decode the token with the same secret
    decoded = decode_access_token(token)
    print(f"Decoded token: {decoded}")

    # Test the users endpoint with this token
    import subprocess

    print(f"\n🔍 Testing /users/ endpoint with valid token...")

    curl_command = [
        "curl", "-X", "GET",
        "http://localhost:8000/users/",
        "-H", "Authorization: Bearer " + token,
        "-H", "Content-Type: application/json",
        "-v"
    ]

    try:
        result = subprocess.run(curl_command, capture_output=True, text=True, timeout=30)
        print(f"Status Code: {result.returncode}")
        print(f"Response: {result.stdout}")
        if result.stderr:
            print(f"Error Output: {result.stderr}")
    except subprocess.TimeoutExpired:
        print("❌ Request timed out")
    except Exception as e:
        print(f"❌ Error making request: {e}")

if __name__ == "__main__":
    asyncio.run(create_test_token())