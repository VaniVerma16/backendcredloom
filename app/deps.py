from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from supabase import Client

from .supabase_client import get_supabase_client
from .security import verify_jwt_token, get_wallet_from_token
from . import crud

security = HTTPBearer()


def get_db() -> Client:
    return get_supabase_client()


def get_current_wallet(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Client = Depends(get_db)
) -> str:
    """Extract and verify wallet from JWT token."""
    token = credentials.credentials
    payload = verify_jwt_token(token)
    
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )
    
    wallet = payload.get("wallet")
    if not wallet:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    return wallet.lower()


def require_active_profile(wallet: str, db: Client):
    """Check if wallet has an active credit profile and is not frozen."""
    profile = crud.get_credit_profile(db, wallet)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Credit profile not found. Please complete onboarding."
        )
    
    if profile.risk_state == "frozen":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is frozen. Contact support."
        )
    
    return profile
