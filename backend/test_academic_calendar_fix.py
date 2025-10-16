#!/usr/bin/env python3
"""
Test script to verify academic calendar endpoints work for both superadmin and branch_admin
"""

import requests
import json

def test_academic_calendar_endpoints():
    """Test that academic calendar endpoints work for both admin roles"""

    print("🧪 Testing Academic Calendar Endpoints for Admin Roles\n")

    base_url = "https://school.dablietech.club"

    # Test endpoints
    endpoints = [
        "/academic-calendar/academic-years/current",
        "/academic-calendar/academic-years"
    ]

    # You'll need to provide actual tokens for testing
    # superadmin_token = "your_superadmin_token_here"
    # branch_admin_token = "your_branch_admin_token_here"

    print("⚠️  Note: This test requires actual authentication tokens")
    print("   To test manually, use these curl commands:\n")

    print("🔸 For Superadmin:")
    print(f"curl -H 'Authorization: Bearer SUPERADMIN_TOKEN' {base_url}/academic-calendar/academic-years/current")
    print(f"curl -H 'Authorization: Bearer SUPERADMIN_TOKEN' {base_url}/academic-calendar/academic-years")

    print("\n🔸 For Branch Admin:")
    print(f"curl -H 'Authorization: Bearer BRANCH_ADMIN_TOKEN' {base_url}/academic-calendar/academic-years/current")
    print(f"curl -H 'Authorization: Bearer BRANCH_ADMIN_TOKEN' {base_url}/academic-calendar/academic-years")

    print("\n📋 Expected Results:")
    print("✅ Both roles should return the same current academic year")
    print("✅ Both roles should see the same list of academic years")
    print("✅ No 404 errors for branch_admin")

    print("\n🔧 Changes Made:")
    print("- Removed branch_id filter from /academic-years/current endpoint")
    print("- Removed branch_id filter from /academic-years list endpoint")
    print("- Academic years are now treated as system-wide data")
    print("- All admin roles (superadmin, hq_admin, branch_admin) see the same academic years")

if __name__ == "__main__":
    test_academic_calendar_endpoints()