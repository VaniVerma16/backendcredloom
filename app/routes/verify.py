from fastapi import APIRouter, Depends, HTTPException, status

from .. import schemas, crud
from ..deps import get_db, get_current_wallet
from ..services import credit_engine
router = APIRouter(prefix="/verify", tags=["verify"])


@router.post("/start", response_model=schemas.VerificationStartResponse)
def start_verification(
    request: schemas.VerificationStartRequest,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Initiate verification with a provider."""
    # Create verification record
    verification = crud.create_verification(db, wallet, request.provider)
    
    # Generate redirect URL (placeholder - integrate with actual providers)
    redirect_url = f"/verify/{request.provider}/redirect?verification_id={verification.id}"
    
    return schemas.VerificationStartResponse(
        redirect_url=redirect_url,
        verification_id=str(verification.id)
    )


@router.post("/callback/{provider}")
def verification_callback(
    provider: str,
    payload: dict,
    db=Depends(get_db)
):
    """Webhook callback from verification provider."""
    # Verify provider signature (implementation depends on provider)
    # For MVP, accept payload with verification_id, proof_hash, score
    
    verification_id = payload.get("verification_id")
    proof_hash = payload.get("proof_hash")
    score = payload.get("score")
    expires_at = payload.get("expires_at")
    
    if not verification_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing verification_id"
        )
    
    # Update verification
    verification = crud.update_verification(
        db,
        verification_id,
        status="verified",
        proof_hash=proof_hash,
        score=score,
        expires_at=expires_at
    )
    
    if verification:
        # Trigger credit recompute
        credit_engine.recompute_credit_profile(db, verification.wallet)
    return {"status": "verified", "verification_id": verification_id}


@router.post("/submit", response_model=dict)
def submit_verification(
    request: schemas.VerificationSubmitRequest,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Submit verification proof (for proof-based providers)."""
    verification = crud.update_verification(
        db,
        request.verification_id,
        status="verified",
        proof_hash=request.proof_hash,
        score=request.score
    )
    
    if not verification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verification not found"
        )
    
    # Trigger credit recompute
    credit_engine.recompute_credit_profile(db, verification.wallet)
    return {
        "verification_id": request.verification_id,
        "status": "verified",
        "message": "Verification submitted successfully"
    }


@router.get("/status", response_model=list[schemas.VerificationStatusResponse])
def get_verification_status(
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get verification status for all providers."""
    verifications = crud.get_verifications_by_wallet(db, wallet)
    
    return [
        schemas.VerificationStatusResponse(
            provider=v.provider,
            status=v.status,
            score=v.score,
            verified_at=v.verified_at,
            expires_at=v.expires_at
        )
        for v in verifications
    ]
