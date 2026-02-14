from fastapi import APIRouter, Depends, HTTPException, status, Query

from .. import schemas, crud, config
from ..deps import get_db, get_current_wallet, require_active_profile
from ..services import credit_engine, tier_eligibility

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


@router.post("/start", response_model=schemas.OnboardingStartResponse)
def start_onboarding(
    request: schemas.OnboardingStartRequest,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Start onboarding process. Creates user/profile if needed."""
    user = crud.get_or_create_user(db, wallet)
    
    # Create or update profile
    profile = crud.get_profile(db, wallet)
    if not profile:
        crud.create_or_update_profile(
            db,
            wallet,
            user.id,
            tier=1,
            display_handle=request.display_handle,
            country_code=request.country_code
        )
        # Also create credit profile
        crud.create_credit_profile(db, wallet, tier=1)
    
    return schemas.OnboardingStartResponse(
        wallet=wallet,
        user_id=user.id,
        tier=profile.tier if profile else 1,
        message="Onboarding started. Set tier with PUT /me/tier"
    )


@router.get("/me", response_model=schemas.UserResponse)
def get_me(wallet: str = Depends(get_current_wallet), db=Depends(get_db)):
    """Get current user profile."""
    user = crud.get_user_by_wallet(db, wallet)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return schemas.UserResponse(
        id=user.id,
        primary_wallet=user.primary_wallet,
        created_at=user.created_at
    )


@router.get("/me/tier")
def get_tier(wallet: str = Depends(get_current_wallet), db=Depends(get_db)):
    """Get current tier."""
    profile = crud.get_credit_profile(db, wallet)
    if not profile:
        return {"tier": None, "message": "No tier set. Use PUT /me/tier to set tier."}
    return {"tier": profile.tier}


@router.put("/me/tier")
def update_tier(
    request: schemas.TierUpdateRequest,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Set or update tier. Validates tier eligibility before allowing."""
    if request.tier not in [1, 2, 3]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tier must be 1, 2, or 3"
        )
    
    # Check tier eligibility
    eligibility = tier_eligibility.check_tier_eligibility(db, wallet, request.tier)
    if not eligibility["eligible"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tier {request.tier} requirements not met",
            headers={"X-Missing-Requirements": ",".join(eligibility["missing_requirements"])}
        )
    
    # Update tier in profile and credit profile. Create profile if missing.
    profile = crud.get_profile(db, wallet)
    if profile:
        user_id = profile.user_id
    else:
        user = crud.get_or_create_user(db, wallet)
        user_id = user.id

    crud.create_or_update_profile(
        db,
        wallet,
        user_id,
        tier=request.tier,
        display_handle=None,
        country_code=None,
        additional_data=(request.additional_data or {})
    )

    crud.update_credit_profile(db, wallet, tier=request.tier)
    
    # Trigger credit recompute
    credit_engine.recompute_credit_profile(db, wallet)
    return {"tier": request.tier, "message": "Tier updated. Credit score recalculated."}


@router.get("/me/tier-requirements", response_model=schemas.TierRequirementsResponse)
def get_tier_requirements(
    target_tier: int,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get tier requirements summary for a target tier."""
    if target_tier not in [1, 2, 3]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tier must be 1, 2, or 3"
        )
    
    summary = tier_eligibility.get_tier_requirements_summary(db, wallet, target_tier)
    return schemas.TierRequirementsResponse(**summary)


@router.get("/me/terms", response_model=schemas.TermsResponse)
def get_terms(
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get terms (APR bounds, grace days, limits, insurer eligibility) for current tier."""
    profile = crud.get_credit_profile(db, wallet)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Credit profile not found. Complete onboarding first."
        )
    
    tier_limits = config.TIER_LIMITS.get(profile.tier, config.TIER_LIMITS[1])
    
    return schemas.TermsResponse(
        min_apr_bps=config.APR_MIN_BPS,
        max_apr_bps=config.APR_MAX_BPS,
        grace_days=profile.grace_days,
        max_amount=profile.max_loan_amount,
        max_duration_days=profile.max_duration_days,
        insurer_eligible=tier_limits.get("insurer_eligible", False)
    )


@router.get("/me/credit", response_model=schemas.CreditProfileResponse)
def get_credit_profile(
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get credit profile with score, risk state, limits, and explanations."""
    profile = crud.get_credit_profile(db, wallet)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Credit profile not found. Set tier first."
        )
    
    # Get explanations by recomputing (or store them in DB)
    # For now, recompute to get fresh explanations
    credit_engine.recompute_credit_profile(db, wallet)
    computed = crud.get_credit_profile(db, wallet)
    return schemas.CreditProfileResponse(
        wallet=profile.wallet,
        tier=profile.tier,
        credit_score=profile.credit_score,
        risk_points=profile.risk_points,
        risk_state=profile.risk_state,
        max_loan_amount=profile.max_loan_amount,
        max_duration_days=profile.max_duration_days,
        grace_days=profile.grace_days,
        explanations=computed.get("explanations", []),
        updated_at=profile.updated_at
    )
