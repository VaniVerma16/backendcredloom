import os
import secrets
import time
from datetime import datetime, timedelta
from typing import Optional
import jwt
from eth_account import Account
from eth_account.messages import encode_defunct

from .config import JWT_SECRET, JWT_ALGO, JWT_TTL_SECONDS, NONCE_TTL_SECONDS
import hashlib
import os
import hmac


# Nonce storage (in-memory for MVP; use Redis in production)
_nonce_store: dict[str, dict] = {}


def generate_nonce(wallet: str) -> str:
    """Generate a nonce for wallet signature verification."""
    nonce = secrets.token_hex(32)
    expires_at = datetime.utcnow() + timedelta(seconds=NONCE_TTL_SECONDS)
    
    _nonce_store[wallet.lower()] = {
        "nonce": nonce,
        "expires_at": expires_at.timestamp(),
        "used": False
    }
    
    return nonce


def get_nonce(wallet: str) -> Optional[str]:
    """Get the current nonce for a wallet."""
    entry = _nonce_store.get(wallet.lower())
    if not entry:
        return None
    
    # Check expiration
    if datetime.utcnow().timestamp() > entry["expires_at"]:
        del _nonce_store[wallet.lower()]
        return None
    
    return entry["nonce"]


def verify_nonce(wallet: str, nonce: str) -> bool:
    """Verify and mark a nonce as used."""
    entry = _nonce_store.get(wallet.lower())
    if not entry:
        return False
    
    if entry["used"]:
        return False
    
    if datetime.utcnow().timestamp() > entry["expires_at"]:
        del _nonce_store[wallet.lower()]
        return False
    
    if entry["nonce"] != nonce:
        return False
    
    # Mark as used
    entry["used"] = True
    return True


def verify_wallet_signature(wallet: str, message: str, signature: str) -> bool:
    """Verify an Ethereum wallet signature."""
    try:
        # Recover the address from the signature
        message_hash = encode_defunct(text=message)
        recovered_address = Account.recover_message(message_hash, signature=signature)
        
        # Compare addresses (case-insensitive)
        return recovered_address.lower() == wallet.lower()
    except Exception:
        return False


def create_jwt_token(wallet: str, user_id: str) -> str:
    """Create a JWT token for authenticated users."""
    payload = {
        "wallet": wallet.lower(),
        "user_id": user_id,
        "exp": datetime.utcnow() + timedelta(seconds=JWT_TTL_SECONDS),
        "iat": datetime.utcnow()
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


def verify_jwt_token(token: str) -> Optional[dict]:
    """Verify and decode a JWT token."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_wallet_from_token(token: str) -> Optional[str]:
    """Extract wallet address from JWT token."""
    payload = verify_jwt_token(token)
    if payload:
        return payload.get("wallet")
    return None


# Password helpers
def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 and a random salt.

    Stored format: salt_hex$hash_hex
    """
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 200_000)
    return f"{salt.hex()}${dk.hex()}"


def verify_password(password: str, hashed: str) -> bool:
    try:
        salt_hex, dk_hex = hashed.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 200_000)
        return hmac.compare_digest(dk, expected)
    except Exception:
        return False
