from fastapi import APIRouter, Depends, HTTPException, status, Query
from datetime import datetime

from .. import schemas, crud, security
from ..deps import get_db

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/nonce", response_model=schemas.NonceResponse)
def get_nonce(wallet: str = Query(..., description="Wallet address (0x...)"), db=Depends(get_db)):
    """Get a nonce for wallet signature verification."""
    nonce = security.generate_nonce(wallet)
    expires_at = datetime.utcnow()
    from ..config import NONCE_TTL_SECONDS
    from datetime import timedelta
    expires_at = expires_at + timedelta(seconds=NONCE_TTL_SECONDS)
    
    return schemas.NonceResponse(nonce=nonce, expires_at=expires_at)


@router.post("/verify", response_model=schemas.VerifyResponse)
def verify_signature(request: schemas.VerifyRequest, db=Depends(get_db)):
    """Verify wallet signature and return JWT token."""
    wallet = request.wallet.lower()
    
    # Get nonce from message
    # Expected format: "Credloom Login Nonce: <nonce>"
    if not request.message.startswith("Credloom Login Nonce: "):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid message format"
        )
    
    nonce = request.message.replace("Credloom Login Nonce: ", "").strip()
    
    # Verify nonce
    if not security.verify_nonce(wallet, nonce):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired nonce"
        )
    
    # Verify signature
    if not security.verify_wallet_signature(wallet, request.message, request.signature):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid signature"
        )
    
    # Get or create user
    user = crud.get_or_create_user(db, wallet)
    
    # Create or update wallet record
    crud.create_or_update_wallet(db, wallet, user.id)
    
    # Create JWT token
    token = security.create_jwt_token(wallet, user.id)
    
    return schemas.VerifyResponse(token=token, wallet=wallet, user_id=user.id)


@router.post("/register", response_model=schemas.RegisterResponse)
def register(request: schemas.RegisterRequest, db=Depends(get_db)):
    """Register a new user with username/password and primary wallet.

    This will create a user row with `username` and `password_hash`, and link the provided wallet.
    If the username already exists, returns 400.
    """
    # Check username uniqueness
    existing = crud.get_user_by_username(db, request.username)
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already taken")

    # Hash password
    password_hash = security.hash_password(request.password)

    user = crud.create_user_with_credentials(db, request.username, password_hash, request.wallet)
    # Create profile + credit profile with selected tier
    profile = crud.get_profile(db, request.wallet)
    if not profile:
        crud.create_or_update_profile(
            db,
            request.wallet,
            user.id,
            tier=int(request.tier),
            display_handle=None,
            country_code=None,
            additional_data={}
        )
    credit = crud.get_credit_profile(db, request.wallet)
    if not credit:
        crud.create_credit_profile(db, request.wallet, tier=int(request.tier))
    else:
        crud.update_credit_profile(db, request.wallet, tier=int(request.tier))


    return schemas.RegisterResponse(user_id=user.id, wallet=user.primary_wallet, username=user.username, tier=int(request.tier))



@router.post("/login")
def login(request: schemas.LoginRequest, db=Depends(get_db)):
    """Login with username/password and receive JWT."""
    user = crud.get_user_by_username(db, request.username)
    if not user or not user.password_hash:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    if not security.verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = security.create_jwt_token(user.primary_wallet, user.id)
    return schemas.VerifyResponse(token=token, wallet=user.primary_wallet, user_id=user.id)
