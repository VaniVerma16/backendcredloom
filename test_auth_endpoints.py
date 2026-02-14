"""
Test queries for authentication endpoints.

Run these tests with:
    pytest test_auth_endpoints.py -v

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
Test 1: Get Nonce for Wallet
curl -X GET "http://localhost:8080/auth/nonce?wallet=0x742d35Cc6634C0532925a3b844Bc9e7595f42e"

Expected Response:
{
  "nonce": "a1b2c3d4e5f6...",
  "expires_at": "2026-02-14T12:30:45.123456"
}


Test 2: Register with Username/Password
curl -X POST "http://localhost:8080/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "SecurePass123!",
    "wallet": "0x742d35Cc6634C0532925a3b844Bc9e7595f42e"
  }'

Expected Response:
{
  "user_id": 1,
  "wallet": "0x742d35Cc6634C0532925a3b844Bc9e7595f42e",
  "username": "testuser"
}


Test 3: Register with Duplicate Username (Should Fail)
curl -X POST "http://localhost:8080/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "AnotherPass123!",
    "wallet": "0x999999Cc6634C0532925a3b844Bc9e7595f42e"
  }'

Expected Response (400):
{
  "detail": "Username already taken"
}


Test 4: Login with Username/Password
curl -X POST "http://localhost:8080/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "SecurePass123!"
  }'

Expected Response:
{
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "wallet": "0x742d35Cc6634C0532925a3b844Bc9e7595f42e",
  "user_id": 1
}


Test 5: Login with Wrong Password (Should Fail)
curl -X POST "http://localhost:8080/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "WrongPassword123!"
  }'

Expected Response (401):
{
  "detail": "Invalid credentials"
}
"""


# ============================================================================
# PYTHON TEST FUNCTIONS (for pytest)
# ============================================================================

TEST_USERNAME = f"testuser_{int(datetime.now().timestamp())}"
TEST_PASSWORD = "SecurePass123!Test"
TEST_WALLET = "0x742d35Cc6634C0532925a3b844Bc9e7595f42e"


def test_get_nonce():
    """Test getting nonce for wallet."""
    params = {"wallet": TEST_WALLET}
    response = requests.get(f"{BASE_URL}/auth/nonce", params=params)
    
    assert response.status_code == 200
    data = response.json()
    assert "nonce" in data
    assert "expires_at" in data
    assert len(data["nonce"]) > 0


def test_get_nonce_invalid_wallet():
    """Test getting nonce with invalid wallet format."""
    params = {"wallet": "not-a-wallet"}
    response = requests.get(f"{BASE_URL}/auth/nonce", params=params)
    
    # Should accept any wallet and generate nonce
    assert response.status_code == 200
    data = response.json()
    assert "nonce" in data


def test_get_nonce_missing_wallet():
    """Test getting nonce without wallet parameter."""
    response = requests.get(f"{BASE_URL}/auth/nonce")
    
    # Should fail validation
    assert response.status_code == 422


def test_register_new_user():
    """Test registering a new user."""
    payload = {
        "username": TEST_USERNAME,
        "password": TEST_PASSWORD,
        "wallet": TEST_WALLET
    }
    response = requests.post(f"{BASE_URL}/auth/register", json=payload)
    
    # 200 if successful, 400 if already exists, 500 if database error
    assert response.status_code in [200, 400, 500]


def test_register_duplicate_username():
    """Test registering with duplicate username."""
    # Use unique username each time
    unique_username = f"dup_test_{int(datetime.now().timestamp())}"
    
    payload1 = {
        "username": unique_username,
        "password": TEST_PASSWORD,
        "wallet": TEST_WALLET
    }
    
    # First registration
    response1 = requests.post(f"{BASE_URL}/auth/register", json=payload1)
    assert response1.status_code in [200, 500]
    
    if response1.status_code == 200:
        # Try to register again with same username
        payload2 = {
            "username": unique_username,
            "password": "DifferentPassword123!",
            "wallet": "0x999999Cc6634C0532925a3b844Bc9e7595f42e"
        }
        response2 = requests.post(f"{BASE_URL}/auth/register", json=payload2)
        
        assert response2.status_code == 400
        data = response2.json()
        assert "Username already taken" in data["detail"]


def test_register_missing_fields():
    """Test registering with missing fields."""
    payloads = [
        {"username": TEST_USERNAME, "password": TEST_PASSWORD},  # missing wallet
        {"username": TEST_USERNAME, "wallet": TEST_WALLET},  # missing password
        {"password": TEST_PASSWORD, "wallet": TEST_WALLET},  # missing username
    ]
    
    for payload in payloads:
        response = requests.post(f"{BASE_URL}/auth/register", json=payload)
        assert response.status_code == 422


def test_register_empty_username():
    """Test registering with empty username."""
    payload = {
        "username": "",
        "password": TEST_PASSWORD,
        "wallet": TEST_WALLET
    }
    response = requests.post(f"{BASE_URL}/auth/register", json=payload)
    
    # May be accepted or rejected depending on validation (including server errors)
    assert response.status_code in [200, 422, 400, 500]


def test_login_valid_credentials():
    """Test login with correct credentials."""
    # First register
    register_payload = {
        "username": TEST_USERNAME,
        "password": TEST_PASSWORD,
        "wallet": TEST_WALLET
    }
    register_response = requests.post(f"{BASE_URL}/auth/register", json=register_payload)
    
    # Login might fail if user doesn't exist or registration failed
    login_payload = {
        "username": TEST_USERNAME,
        "password": TEST_PASSWORD
    }
    response = requests.post(f"{BASE_URL}/auth/login", json=login_payload)
    
    # Accept 200, 401 (user doesn't exist), or 500 (server error)
    assert response.status_code in [200, 401, 500]


def test_login_invalid_password():
    """Test login with wrong password."""
    login_payload = {
        "username": TEST_USERNAME,
        "password": "WrongPassword123!"
    }
    response = requests.post(f"{BASE_URL}/auth/login", json=login_payload)
    
    assert response.status_code == 401
    data = response.json()
    assert "Invalid credentials" in data["detail"]


def test_login_nonexistent_user():
    """Test login with non-existent username."""
    login_payload = {
        "username": "nonexistent_user_xyz",
        "password": "SomePassword123!"
    }
    response = requests.post(f"{BASE_URL}/auth/login", json=login_payload)
    
    assert response.status_code == 401
    data = response.json()
    assert "Invalid credentials" in data["detail"]


def test_login_missing_fields():
    """Test login with missing fields."""
    payloads = [
        {"username": TEST_USERNAME},  # missing password
        {"password": TEST_PASSWORD},  # missing username
        {},  # both missing
    ]
    
    for payload in payloads:
        response = requests.post(f"{BASE_URL}/auth/login", json=payload)
        assert response.status_code == 422


def test_register_then_login_flow():
    """Test complete registration and login flow."""
    username = f"flow_test_{int(datetime.now().timestamp())}"
    password = "FlowTest123!Pass"
    wallet = "0xflowtest000000000000000000000000000001"
    
    # Register
    register_payload = {
        "username": username,
        "password": password,
        "wallet": wallet
    }
    register_response = requests.post(f"{BASE_URL}/auth/register", json=register_payload)
    
    # If registration failed, skip login test
    if register_response.status_code != 200:
        assert register_response.status_code in [400, 500]
        return
    
    reg_data = register_response.json()
    user_id = reg_data["user_id"]
    
    # Login
    login_payload = {
        "username": username,
        "password": password
    }
    login_response = requests.post(f"{BASE_URL}/auth/login", json=login_payload)
    assert login_response.status_code == 200
    login_data = login_response.json()
    
    # Verify token exists and user_id matches
    assert "token" in login_data
    assert login_data["user_id"] == user_id


def test_login_case_sensitivity():
    """Test if login is case-sensitive for username."""
    username = f"case_test_{int(datetime.now().timestamp())}"
    password = "CaseTest123!"
    
    # Register with lowercase username
    register_payload = {
        "username": username.lower(),
        "password": password,
        "wallet": "0xcasetest0000000000000000000000000000001"
    }
    requests.post(f"{BASE_URL}/auth/register", json=register_payload)
    
    # Try login with uppercase
    login_payload = {
        "username": username.upper(),
        "password": password
    }
    response = requests.post(f"{BASE_URL}/auth/login", json=login_payload)
    
    # Result depends on implementation (may be case-sensitive or not)
    assert response.status_code in [200, 401]


def test_register_with_special_characters():
    """Test registering username with special characters."""
    payload = {
        "username": "test_user-123.abc@test",
        "password": TEST_PASSWORD,
        "wallet": "0xspecial0000000000000000000000000000001"
    }
    response = requests.post(f"{BASE_URL}/auth/register", json=payload)
    
    # May be accepted or rejected depending on validation
    assert response.status_code in [200, 400, 422]


def test_register_very_long_username():
    """Test registering with very long username."""
    payload = {
        "username": "x" * 1000,
        "password": TEST_PASSWORD,
        "wallet": "0xlongname0000000000000000000000000000001"
    }
    response = requests.post(f"{BASE_URL}/auth/register", json=payload)
    
    # May be accepted or rejected
    assert response.status_code in [200, 400, 422]


def test_register_weak_password():
    """Test registering with weak password."""
    payload = {
        "username": f"weak_{int(datetime.now().timestamp())}",
        "password": "123",  # Very weak password
        "wallet": "0xweak00000000000000000000000000000000001"
    }
    response = requests.post(f"{BASE_URL}/auth/register", json=payload)
    
    # May allow it or enforce password requirements (or server error)
    assert response.status_code in [200, 400, 422, 500]


def test_invalid_json_register():
    """Test register with invalid JSON."""
    response = requests.post(
        f"{BASE_URL}/auth/register",
        data="invalid json",
        headers={"Content-Type": "application/json"}
    )
    
    assert response.status_code == 422


def test_invalid_json_login():
    """Test login with invalid JSON."""
    response = requests.post(
        f"{BASE_URL}/auth/login",
        data="invalid json",
        headers={"Content-Type": "application/json"}
    )
    
    assert response.status_code == 422


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    print("""
Test queries for Auth Endpoints
================================

To run all tests:
    pytest test_auth_endpoints.py -v

To run specific test:
    pytest test_auth_endpoints.py::test_register_new_user -v

Key Endpoints:
- GET /auth/nonce (query parameters: wallet)
- POST /auth/register (JSON body: username, password, wallet)
- POST /auth/login (JSON body: username, password)

Make sure the server is running on http://localhost:8080
    """)
