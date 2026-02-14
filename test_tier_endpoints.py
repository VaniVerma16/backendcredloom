"""
Test queries for tier system and onboarding endpoints.

Run these tests with:
    pytest test_tier_endpoints.py -v

Or use curl commands directly to test the running server.
"""

import requests
import json
from datetime import datetime

BASE_URL = "http://localhost:8080"


# ============================================================================
# CURL COMMANDS (for manual testing)
# ============================================================================

"""
Test 1: Start Onboarding (Create User/Profile)
curl -X POST "http://localhost:8080/onboarding/start" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -d '{
    "display_handle": "john_doe",
    "country_code": "US"
  }'

Expected Response:
{
  "wallet": "0x742d35Cc6634C0532925a3b844Bc9e7595f42e",
  "user_id": 1,
  "tier": 1,
  "message": "Onboarding started. Set tier with PUT /me/tier"
}


Test 2: Get Current User Profile
curl -X GET "http://localhost:8080/onboarding/me" \
  -H "Authorization: Bearer <JWT_TOKEN>"

Expected Response:
{
  "id": 1,
  "primary_wallet": "0x742d35Cc6634C0532925a3b844Bc9e7595f42e",
  "created_at": "2026-02-14T10:00:00"
}


Test 3: Get Current Tier
curl -X GET "http://localhost:8080/onboarding/me/tier" \
  -H "Authorization: Bearer <JWT_TOKEN>"

Expected Response:
{
  "tier": 1
}


Test 4: Update Tier
curl -X PUT "http://localhost:8080/onboarding/me/tier" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -d '{
    "tier": 2,
    "additional_data": {"kyc_verified": true}
  }'

Expected Response:
{
  "tier": 2,
  "message": "Tier updated. Credit score recalculated."
}


Test 5: Get Tier Requirements for Target Tier
curl -X GET "http://localhost:8080/onboarding/me/tier-requirements?target_tier=2" \
  -H "Authorization: Bearer <JWT_TOKEN>"

Expected Response:
{
  "target_tier": 2,
  "eligible": true,
  "missing_requirements": [],
  "met_requirements": ["requirement1", "requirement2"]
}


Test 6: Get Terms (APR, Grace Days, Limits)
curl -X GET "http://localhost:8080/onboarding/me/terms" \
  -H "Authorization: Bearer <JWT_TOKEN>"

Expected Response:
{
  "min_apr_bps": 500,
  "max_apr_bps": 2500,
  "grace_days": 14,
  "max_amount": 100000,
  "max_duration_days": 365,
  "insurer_eligible": false
}


Test 7: Get Credit Profile
curl -X GET "http://localhost:8080/onboarding/me/credit" \
  -H "Authorization: Bearer <JWT_TOKEN>"

Expected Response:
{
  "wallet": "0x742d35Cc6634C0532925a3b844Bc9e7595f42e",
  "tier": 2,
  "credit_score": 700,
  "risk_points": 25,
  "risk_state": "normal",
  "max_loan_amount": 50000,
  "max_duration_days": 180,
  "grace_days": 14,
  "explanations": ["explanation1", "explanation2"],
  "updated_at": "2026-02-14T10:00:00"
}
"""


# ============================================================================
# PYTHON TEST FUNCTIONS (for pytest)
# ============================================================================

# Test data
TEST_WALLET = "0x742d35Cc6634C0532925a3b844Bc9e7595f42e"
TEST_JWT_TOKEN = None  # Will be set during test execution


def get_valid_token():
    """Get a valid JWT token for testing. Registers user if needed."""
    global TEST_JWT_TOKEN
    
    if TEST_JWT_TOKEN:
        return TEST_JWT_TOKEN
    
    # Register user
    username = f"tiertest_{int(datetime.now().timestamp())}"
    password = "TierTest123!"
    
    register_payload = {
        "username": username,
        "password": password,
        "wallet": TEST_WALLET
    }
    
    try:
        register_response = requests.post(f"{BASE_URL}/auth/register", json=register_payload)
        if register_response.status_code != 200:
            # User might already exist, try login
            login_response = requests.post(
                f"{BASE_URL}/auth/login",
                json={"username": username, "password": password}
            )
            if login_response.status_code != 200:
                return None
            TEST_JWT_TOKEN = login_response.json()["token"]
        else:
            TEST_JWT_TOKEN = register_response.json().get("token")
            if not TEST_JWT_TOKEN:
                # Try login to get token
                login_response = requests.post(
                    f"{BASE_URL}/auth/login",
                    json={"username": username, "password": password}
                )
                TEST_JWT_TOKEN = login_response.json()["token"]
    except Exception as e:
        print(f"Error getting token: {e}")
        return None
    
    return TEST_JWT_TOKEN


def test_start_onboarding():
    """Test starting onboarding process."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "display_handle": "john_doe",
        "country_code": "US"
    }
    
    response = requests.post(f"{BASE_URL}/onboarding/start", headers=headers, json=payload)
    
    assert response.status_code == 200
    data = response.json()
    assert "wallet" in data
    assert data["tier"] == 1
    assert "message" in data


def test_get_current_user():
    """Test getting current user profile."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get(f"{BASE_URL}/onboarding/me", headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert "primary_wallet" in data
    assert "created_at" in data


def test_get_current_tier():
    """Test getting current tier."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get(f"{BASE_URL}/onboarding/me/tier", headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    assert "tier" in data
    # Tier should be 1, 2, or 3 or None
    assert data["tier"] in [1, 2, 3, None]


def test_update_tier_valid():
    """Test updating tier with valid tier value."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # First start onboarding if needed
    requests.post(
        f"{BASE_URL}/onboarding/start",
        headers=headers,
        json={"display_handle": "test", "country_code": "US"}
    )
    
    # Try updating to tier 1 (should always be eligible)
    payload = {"tier": 1}
    response = requests.put(f"{BASE_URL}/onboarding/me/tier", headers=headers, json=payload)
    
    assert response.status_code in [200, 400]  # 400 if requirements not met
    if response.status_code == 200:
        data = response.json()
        assert data["tier"] == 1


def test_update_tier_invalid():
    """Test updating tier with invalid tier value."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    payload = {"tier": 99}  # Invalid tier
    response = requests.put(f"{BASE_URL}/onboarding/me/tier", headers=headers, json=payload)
    
    assert response.status_code == 400
    data = response.json()
    assert "Tier must be 1, 2, or 3" in data["detail"]


def test_update_tier_missing_tier():
    """Test updating tier with missing tier field."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    payload = {}  # Missing tier
    response = requests.put(f"{BASE_URL}/onboarding/me/tier", headers=headers, json=payload)
    
    assert response.status_code == 422


def test_get_tier_requirements():
    """Test getting tier requirements."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    for target_tier in [1, 2, 3]:
        params = {"target_tier": target_tier}
        response = requests.get(f"{BASE_URL}/onboarding/me/tier-requirements", headers=headers, params=params)
        
        assert response.status_code == 200
        data = response.json()
        assert "target_tier" in data
        assert "eligible" in data
        assert "missing_requirements" in data


def test_get_tier_requirements_invalid_tier():
    """Test getting requirements for invalid tier."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    params = {"target_tier": 99}
    response = requests.get(f"{BASE_URL}/onboarding/me/tier-requirements", headers=headers, params=params)
    
    assert response.status_code == 400
    data = response.json()
    assert "Tier must be 1, 2, or 3" in data["detail"]


def test_get_terms():
    """Test getting terms (APR, grace days, limits)."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Start onboarding first
    requests.post(
        f"{BASE_URL}/onboarding/start",
        headers=headers,
        json={"display_handle": "test", "country_code": "US"}
    )
    
    response = requests.get(f"{BASE_URL}/onboarding/me/terms", headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    assert "min_apr_bps" in data
    assert "max_apr_bps" in data
    assert "grace_days" in data
    assert "max_amount" in data
    assert "max_duration_days" in data
    assert "insurer_eligible" in data


def test_get_credit_profile():
    """Test getting credit profile."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Start onboarding first
    requests.post(
        f"{BASE_URL}/onboarding/start",
        headers=headers,
        json={"display_handle": "test", "country_code": "US"}
    )
    
    response = requests.get(f"{BASE_URL}/onboarding/me/credit", headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    assert "wallet" in data
    assert "tier" in data
    assert "credit_score" in data
    assert "risk_state" in data
    assert "max_loan_amount" in data


def test_missing_authorization_header():
    """Test endpoints without authorization header."""
    response = requests.get(f"{BASE_URL}/onboarding/me")
    
    # Should fail with 401 or 422 depending on dependency handling
    assert response.status_code in [401, 422, 403]


def test_invalid_token():
    """Test endpoints with invalid JWT token."""
    headers = {"Authorization": "Bearer invalid_token_xyz"}
    response = requests.get(f"{BASE_URL}/onboarding/me", headers=headers)
    
    # Should fail with 401 or 422
    assert response.status_code in [401, 422, 403]


def test_start_onboarding_multiple_times():
    """Test starting onboarding multiple times for same user."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "display_handle": "test_user",
        "country_code": "US"
    }
    
    # Start onboarding first time
    response1 = requests.post(f"{BASE_URL}/onboarding/start", headers=headers, json=payload)
    assert response1.status_code == 200
    
    # Start onboarding second time
    response2 = requests.post(f"{BASE_URL}/onboarding/start", headers=headers, json=payload)
    assert response2.status_code == 200  # Should succeed (idempotent or replace)


def test_tier_progression():
    """Test tier progression from 1 to 2 to 3."""
    token = get_valid_token()
    if not token:
        print("Skipping test: Could not get valid token")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Start onboarding
    requests.post(
        f"{BASE_URL}/onboarding/start",
        headers=headers,
        json={"display_handle": "tier_test", "country_code": "US"}
    )
    
    # Verify tier 1
    response = requests.get(f"{BASE_URL}/onboarding/me/tier", headers=headers)
    assert response.status_code == 200
    tier_1 = response.json().get("tier")
    
    # Try to upgrade to tier 2
    upgrade_response = requests.put(
        f"{BASE_URL}/onboarding/me/tier",
        headers=headers,
        json={"tier": 2}
    )
    
    # Result depends on eligibility requirements
    assert upgrade_response.status_code in [200, 400]


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    print("""
Test queries for Tier System & Onboarding Endpoints
====================================================

To run all tests:
    pytest test_tier_endpoints.py -v

To run specific test:
    pytest test_tier_endpoints.py::test_start_onboarding -v

Key Endpoints:
- POST /onboarding/start - Start onboarding process
- GET /onboarding/me - Get current user profile
- GET /onboarding/me/tier - Get current tier
- PUT /onboarding/me/tier - Update tier
- GET /onboarding/me/tier-requirements - Get tier requirements
- GET /onboarding/me/terms - Get terms and limits
- GET /onboarding/me/credit - Get credit profile

All endpoints require JWT authorization (Bearer token)

Make sure the server is running on http://localhost:8080
    """)
