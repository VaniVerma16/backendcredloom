from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional

from .. import schemas, crud
from ..deps import get_db, get_current_wallet
from ..services import intent_service

router = APIRouter(prefix="/lender", tags=["lender"])


@router.put("/profile", response_model=schemas.LenderProfileResponse)
def update_lender_profile(
    request: schemas.LenderProfileRequest,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Update lender profile settings."""
    profile = crud.update_lender_profile(
        db,
        wallet,
        active=request.active,
        min_tier=request.min_tier,
        min_score=request.min_score,
        max_duration_days=request.max_duration_days,
        max_amount_per_loan=request.max_amount_per_loan,
        base_apr_bps=request.base_apr_bps,
        insurance_required=request.insurance_required
    )
    
    return schemas.LenderProfileResponse(
        wallet=profile.wallet,
        min_tier=profile.min_tier,
        min_score=profile.min_score,
        max_duration_days=profile.max_duration_days,
        max_amount_per_loan=profile.max_amount_per_loan,
        base_apr_bps=profile.base_apr_bps,
        insurance_required=profile.insurance_required,
        active=profile.active,
        created_at=profile.created_at,
        updated_at=profile.updated_at
    )


@router.get("/profile", response_model=schemas.LenderProfileResponse)
def get_lender_profile(
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get lender profile."""
    profile = crud.get_lender_profile(db, wallet)
    if not profile:
        # Create default profile
        profile = crud.create_lender_profile(db, wallet)
    
    return schemas.LenderProfileResponse(
        wallet=profile.wallet,
        min_tier=profile.min_tier,
        min_score=profile.min_score,
        max_duration_days=profile.max_duration_days,
        max_amount_per_loan=profile.max_amount_per_loan,
        base_apr_bps=profile.base_apr_bps,
        insurance_required=profile.insurance_required,
        active=profile.active,
        created_at=profile.created_at,
        updated_at=profile.updated_at
    )


@router.get("/liquidity", response_model=schemas.LiquidityResponse)
def get_liquidity(
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get lender liquidity position."""
    position = crud.get_liquidity_position(db, wallet, "lender")
    if not position:
        return schemas.LiquidityResponse(
            wallet=wallet,
            role="lender",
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
    return intent_service.create_deposit_intent(wallet, "lender", request.amount)


@router.post("/withdraw-intent", response_model=schemas.IntentResponse)
def create_withdraw_intent(
    request: schemas.WithdrawIntentRequest,
    wallet: str = Depends(get_current_wallet)
):
    """Create withdraw intent. Returns calldata for Vault.withdraw()."""
    return intent_service.create_withdraw_intent(wallet, "lender", request.amount)


@router.get("/loans", response_model=schemas.LoanListResponse)
def get_lender_loans(
    status_filter: Optional[str] = Query(None, alias="status"),
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get lender's loans."""
    loans = crud.get_lender_loans(db, wallet, status=status_filter)
    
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


@router.post("/loans/{loan_id}/claim-default-intent", response_model=schemas.IntentResponse)
def create_claim_default_intent(
    loan_id: str,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Create claim default intent. Returns calldata for LoanManager.claimDefault()."""
    loan = crud.get_loan(db, loan_id)
    if not loan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Loan not found"
        )
    
    if loan.lender_wallet.lower() != wallet:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to claim default for this loan"
        )
    
    return intent_service.create_claim_default_intent(loan_id, wallet)
