from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional

from .. import schemas, crud
from ..deps import get_db, get_current_wallet
from ..services import intent_service

router = APIRouter(prefix="/insurer", tags=["insurer"])


@router.put("/profile", response_model=schemas.InsurerProfileResponse)
def update_insurer_profile(
    request: schemas.InsurerProfileRequest,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Update insurer profile settings."""
    profile = crud.update_insurer_profile(
        db,
        wallet,
        active=request.active,
        min_tier=request.min_tier,
        min_score=request.min_score,
        premium_bps=request.premium_bps,
        max_coverage_amount=request.max_coverage_amount
    )
    
    return schemas.InsurerProfileResponse(
        wallet=profile.wallet,
        min_tier=profile.min_tier,
        min_score=profile.min_score,
        premium_bps=profile.premium_bps,
        max_coverage_amount=profile.max_coverage_amount,
        active=profile.active,
        created_at=profile.created_at,
        updated_at=profile.updated_at
    )


@router.get("/profile", response_model=schemas.InsurerProfileResponse)
def get_insurer_profile(
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get insurer profile."""
    profile = crud.get_insurer_profile(db, wallet)
    if not profile:
        # Create default profile
        profile = crud.create_insurer_profile(db, wallet)
    
    return schemas.InsurerProfileResponse(
        wallet=profile.wallet,
        min_tier=profile.min_tier,
        min_score=profile.min_score,
        premium_bps=profile.premium_bps,
        max_coverage_amount=profile.max_coverage_amount,
        active=profile.active,
        created_at=profile.created_at,
        updated_at=profile.updated_at
    )


@router.get("/liquidity", response_model=schemas.LiquidityResponse)
def get_liquidity(
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get insurer liquidity position."""
    position = crud.get_liquidity_position(db, wallet, "insurer")
    if not position:
        return schemas.LiquidityResponse(
            wallet=wallet,
            role="insurer",
            chain_id=1,
            asset="ETH",
            amount_available=0.0,
            amount_locked=0.0,
            total=0.0
        )
    
    return schemas.LiquidityResponse(
        wallet=position.provider_wallet,
        role=position.role,
        chain_id=position.chain_id,
        asset=position.asset,
        amount_available=position.amount_available,
        amount_locked=position.amount_locked,
        total=position.amount_available + position.amount_locked
    )


@router.post("/deposit-intent", response_model=schemas.IntentResponse)
def create_deposit_intent(
    request: schemas.DepositIntentRequest,
    wallet: str = Depends(get_current_wallet)
):
    """Create deposit intent. Returns calldata for Vault.deposit()."""
    return intent_service.create_deposit_intent(wallet, "insurer", request.amount)


@router.post("/withdraw-intent", response_model=schemas.IntentResponse)
def create_withdraw_intent(
    request: schemas.WithdrawIntentRequest,
    wallet: str = Depends(get_current_wallet)
):
    """Create withdraw intent. Returns calldata for Vault.withdraw()."""
    return intent_service.create_withdraw_intent(wallet, "insurer", request.amount)


@router.get("/loans", response_model=schemas.LoanListResponse)
def get_insurer_loans(
    status_filter: Optional[str] = Query(None, alias="status"),
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get insurer's loans."""
    loans = crud.get_insurer_loans(db, wallet, status=status_filter)
    
    loan_responses = [
        schemas.LoanResponse(
            loan_id=loan.loan_id,
            chain_id=loan.chain_id,
            borrower_wallet=loan.borrower_wallet,
            lender_wallet=loan.lender_wallet,
            insurer_wallet=loan.insurer_wallet,
            principal=loan.principal,
            apr_bps=loan.apr_bps,
            premium_bps=loan.premium_bps,
            collateral=loan.collateral,
            start_ts=loan.start_ts,
            due_ts=loan.due_ts,
            grace_end_ts=loan.grace_end_ts,
            status=loan.status,
            tx_create_hash=loan.tx_create_hash,
            tx_repay_hash=loan.tx_repay_hash,
            tx_default_hash=loan.tx_default_hash,
            created_at=loan.created_at,
            updated_at=loan.updated_at
        )
        for loan in loans
    ]
    
    return schemas.LoanListResponse(loans=loan_responses, total=len(loan_responses))


@router.get("/exposure", response_model=schemas.InsurerExposureResponse)
def get_exposure(
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get insurer exposure by risk bucket."""
    loans = crud.get_insurer_loans(db, wallet, status="active")
    
    total_exposure = sum(loan.principal for loan in loans)
    
    # Group by risk (simplified - could use credit scores)
    by_risk_bucket = {
        "low": 0.0,
        "medium": 0.0,
        "high": 0.0
    }
    
    for loan in loans:
        borrower_profile = crud.get_credit_profile(db, loan.borrower_wallet)
        if borrower_profile:
            if borrower_profile.credit_score >= 700:
                by_risk_bucket["low"] += loan.principal
            elif borrower_profile.credit_score >= 500:
                by_risk_bucket["medium"] += loan.principal
            else:
                by_risk_bucket["high"] += loan.principal
    
    return schemas.InsurerExposureResponse(
        wallet=wallet,
        total_exposure=total_exposure,
        active_loans=len(loans),
        by_risk_bucket=by_risk_bucket
    )
