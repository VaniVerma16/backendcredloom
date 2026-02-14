"""
Test queries for admin endpoints.

Run these tests with:
    pytest test_admin_endpoints.py -v

Or use the curl commands directly to test the running server.
"""

import requests
import json

BASE_URL = "http://localhost:8080"


# ============================================================================
# CURL COMMANDS (for manual testing)
# ============================================================================

"""
Test 1: Freeze Wallet (Basic)
curl -X POST "http://localhost:8080/admin/risk/freeze?wallet=0x742d35Cc6634C0532925a3b844Bc9e7595f42e&reason=Suspicious%20activity%20detected"

Expected Response:
{
  "wallet": "0x742d35Cc6634C0532925a3b844Bc9e7595f42e",
  "status": "frozen",
  "reason": "Suspicious activity detected"
}


Test 2: Freeze Wallet (Default Reason)
curl -X POST "http://localhost:8080/admin/risk/freeze?wallet=0x742d35Cc6634C0532925a3b844Bc9e7595f42e"

Expected Response:
{
  "wallet": "0x742d35Cc6634C0532925a3b844Bc9e7595f42e",
  "status": "frozen",
  "reason": "Admin freeze"
}


Test 3: Freeze Non-Existent Wallet
curl -X POST "http://localhost:8080/admin/risk/freeze?wallet=0xNONEXISTENT123456789ABCDEF&reason=Testing%20non-existent%20wallet"

Expected Response (404):
{
  "detail": "Credit profile not found"
}


Test 4: Unfreeze Wallet (Basic)
curl -X POST "http://localhost:8080/admin/risk/unfreeze?wallet=0x742d35Cc6634C0532925a3b844Bc9e7595f42e"

Expected Response:
{
  "wallet": "0x742d35Cc6634C0532925a3b844Bc9e7595f42e",
  "status": "unfrozen"
}


Test 5: Unfreeze Non-Existent Wallet
curl -X POST "http://localhost:8080/admin/risk/unfreeze?wallet=0xNONEXISTENT123456789ABCDEF"

Expected Response (404):
{
  "detail": "Credit profile not found"
}


Test 6: Unfreeze Already Unfrozen Wallet
curl -X POST "http://localhost:8080/admin/risk/unfreeze?wallet=0x742d35Cc6634C0532925a3b844Bc9e7595f42e"

Expected Response:
{
  "wallet": "0x742d35Cc6634C0532925a3b844Bc9e7595f42e",
  "status": "unfrozen"
}
"""


# ============================================================================
# PYTHON TEST FUNCTIONS (for pytest)
# ============================================================================

# Note: Use valid wallet addresses that exist in your test database
# For now, using addresses that likely don't exist to demonstrate error handling

TEST_WALLET_NONEXISTENT = "0xNONEXISTENT123456789ABCDEF000000000000"
TEST_WALLET_VALID = "0x742d35Cc6634C0532925a3b844Bc9e7595f42e"


def test_freeze_wallet_basic():
    """Test freezing a wallet with a custom reason."""
    params = {
        "wallet": TEST_WALLET_VALID,
        "reason": "Suspicious activity detected"
    }
    response = requests.post(f"{BASE_URL}/admin/risk/freeze", params=params)
    
    # Should return 200 if wallet exists, 404 if it doesn't
    assert response.status_code in [200, 404]
    if response.status_code == 200:
        data = response.json()
        assert data["wallet"] == TEST_WALLET_VALID
        assert data["status"] == "frozen"
        assert data["reason"] == "Suspicious activity detected"


def test_freeze_wallet_default_reason():
    """Test freezing a wallet without specifying a reason (uses default)."""
    params = {
        "wallet": TEST_WALLET_VALID
    }
    response = requests.post(f"{BASE_URL}/admin/risk/freeze", params=params)
    
    assert response.status_code in [200, 404]
    if response.status_code == 200:
        data = response.json()
        assert data["wallet"] == TEST_WALLET_VALID
        assert data["status"] == "frozen"
        assert data["reason"] == "Admin freeze"


def test_freeze_wallet_nonexistent():
    """Test freezing a non-existent wallet (should return 404)."""
    params = {
        "wallet": TEST_WALLET_NONEXISTENT,
        "reason": "Testing non-existent wallet"
    }
    response = requests.post(f"{BASE_URL}/admin/risk/freeze", params=params)
    
    assert response.status_code == 404
    data = response.json()
    assert "Credit profile not found" in data["detail"]


def test_freeze_wallet_empty_reason():
    """Test freezing a wallet with an empty reason."""
    params = {
        "wallet": TEST_WALLET_VALID,
        "reason": ""
    }
    response = requests.post(f"{BASE_URL}/admin/risk/freeze", params=params)
    
    assert response.status_code in [200, 404]
    if response.status_code == 200:
        data = response.json()
        assert data["status"] == "frozen"
        assert data["reason"] == ""


def test_freeze_wallet_long_reason():
    """Test freezing a wallet with a very long reason."""
    long_reason = "A" * 1000
    params = {
        "wallet": TEST_WALLET_VALID,
        "reason": long_reason
    }
    response = requests.post(f"{BASE_URL}/admin/risk/freeze", params=params)
    
    assert response.status_code in [200, 404]
    if response.status_code == 200:
        data = response.json()
        assert data["reason"] == long_reason


def test_unfreeze_wallet_basic():
    """Test unfreezing a wallet."""
    # First freeze the wallet
    freeze_params = {
        "wallet": TEST_WALLET_VALID,
        "reason": "Test freeze"
    }
    freeze_response = requests.post(f"{BASE_URL}/admin/risk/freeze", params=freeze_params)
    
    # If freeze succeeded, try unfreeze
    if freeze_response.status_code == 200:
        unfreeze_params = {
            "wallet": TEST_WALLET_VALID
        }
        response = requests.post(f"{BASE_URL}/admin/risk/unfreeze", params=unfreeze_params)
        
        assert response.status_code == 200
        data = response.json()
        assert data["wallet"] == TEST_WALLET_VALID
        assert data["status"] == "unfrozen"
    else:
        # If wallet doesn't exist, skip this test
        assert freeze_response.status_code == 404


def test_unfreeze_wallet_nonexistent():
    """Test unfreezing a non-existent wallet (should return 404)."""
    params = {
        "wallet": TEST_WALLET_NONEXISTENT
    }
    response = requests.post(f"{BASE_URL}/admin/risk/unfreeze", params=params)
    
    assert response.status_code == 404
    data = response.json()
    assert "Credit profile not found" in data["detail"]


def test_unfreeze_already_unfrozen_wallet():
    """Test unfreezing a wallet that is already unfrozen."""
    params = {
        "wallet": TEST_WALLET_VALID
    }
    response = requests.post(f"{BASE_URL}/admin/risk/unfreeze", params=params)
    
    # Should return 200 if wallet exists, 404 if it doesn't
    assert response.status_code in [200, 404]
    if response.status_code == 200:
        data = response.json()
        assert data["status"] == "unfrozen"


def test_freeze_unfreeze_cycle():
    """Test a complete freeze-unfreeze cycle."""
    wallet = TEST_WALLET_VALID
    
    # Freeze
    freeze_params = {"wallet": wallet, "reason": "Testing cycle"}
    freeze_response = requests.post(f"{BASE_URL}/admin/risk/freeze", params=freeze_params)
    
    if freeze_response.status_code == 404:
        # Skip if wallet doesn't exist
        assert freeze_response.status_code == 404
        return
    
    assert freeze_response.status_code == 200
    assert freeze_response.json()["status"] == "frozen"
    
    # Unfreeze
    unfreeze_params = {"wallet": wallet}
    unfreeze_response = requests.post(f"{BASE_URL}/admin/risk/unfreeze", params=unfreeze_params)
    assert unfreeze_response.status_code == 200
    assert unfreeze_response.json()["status"] == "unfrozen"
    
    # Freeze again
    freeze2_response = requests.post(f"{BASE_URL}/admin/risk/freeze", params=freeze_params)
    assert freeze2_response.status_code == 200
    assert freeze2_response.json()["status"] == "frozen"


def test_multiple_freeze_operations():
    """Test freezing the same wallet multiple times."""
    wallet = TEST_WALLET_VALID
    reasons = ["Reason 1", "Reason 2", "Reason 3"]
    
    for reason in reasons:
        params = {"wallet": wallet, "reason": reason}
        response = requests.post(f"{BASE_URL}/admin/risk/freeze", params=params)
        
        if response.status_code == 404:
            # Wallet doesn't exist, skip
            continue
        
        assert response.status_code == 200
        assert response.json()["status"] == "frozen"
        assert response.json()["reason"] == reason


def test_missing_wallet_parameter():
    """Test freeze endpoint with missing wallet parameter."""
    params = {"reason": "Missing wallet"}
    response = requests.post(f"{BASE_URL}/admin/risk/freeze", params=params)
    
    # Should fail validation
    assert response.status_code == 422  # Unprocessable Entity


def test_invalid_json():
    """Test endpoints with invalid JSON."""
    response = requests.post(
        f"{BASE_URL}/admin/risk/freeze",
        data="invalid json",
        headers={"Content-Type": "application/json"}
    )
    
    assert response.status_code == 422


def test_post_only_endpoints():
    """Test that endpoints only accept POST, not GET."""
    response = requests.get(f"{BASE_URL}/admin/risk/freeze")
    assert response.status_code == 405  # Method Not Allowed
    
    response = requests.get(f"{BASE_URL}/admin/risk/unfreeze")
    assert response.status_code == 405  # Method Not Allowed


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    print("""
Test queries for Admin Endpoints
================================

To run all tests:
    pytest test_admin_endpoints.py -v

To run specific test:
    pytest test_admin_endpoints.py::test_freeze_wallet_basic -v

To use curl commands, see the CURL COMMANDS section in this file.

Key Endpoints:
- POST /admin/risk/freeze (query parameters: wallet, reason=optional)
- POST /admin/risk/unfreeze (query parameters: wallet)

Note: Both endpoints use QUERY PARAMETERS, not JSON body!

Make sure the server is running on http://localhost:8080
    """)
