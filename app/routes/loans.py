from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional

from .. import schemas, crud, config
from ..deps import get_db, get_current_wallet, require_active_profile
from ..services import matching_engine, intent_service, offer_store
from datetime import datetime, timedelta

router = APIRouter(prefix="/loans", tags=["loans"])


@router.post("/quote", response_model=schemas.QuoteResponse)
def get_quotes(
    request: schemas.QuoteRequest,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get loan quotes for a borrower request."""
    # Check profile and risk state
    profile = require_active_profile(wallet, db)
    
    # Get offers from matching engine
    offers = matching_engine.get_quotes(
        db=db,
        borrower_wallet=wallet,
        score=profile.credit_score,
        amount=request.amount,
        duration_days=request.duration_days,
        prefer_insured=request.prefer_insured
    )
    
    if not offers:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching offers found"
        )
    
    # Convert to response format and store offers temporarily
    offer_dicts = []
    for offer in offers:
        offer_dict = offer.to_dict(request.amount)
        # Store offer for intent creation
        stored_offer_id = offer_store.store_offer({
            "lender_wallet": offer.lender_wallet,
            "insurer_wallet": offer.insurer_wallet,
            "amount": request.amount,
            "duration_days": offer.duration_days,
            "apr_bps": offer.apr_bps,
            "premium_bps": offer.premium_bps,
        })
        offer_dict["offer_id"] = stored_offer_id
        offer_dicts.append(offer_dict)
    
    return schemas.QuoteResponse(offers=offer_dicts)


@router.post("/intent", response_model=schemas.LoanIntentResponse)
def create_loan_intent(
    request: schemas.LoanIntentRequest,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Create a loan intent. Returns calldata for frontend to submit."""
    # Check profile and risk state
    profile = require_active_profile(wallet, db)
    
    # Check for active cooldown
    if crud.has_active_cooldown(db, wallet):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is in cooldown period"
        )
    
    # Get offer from store
    offer = offer_store.get_offer(request.offer_id)
    if not offer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Offer not found or expired"
        )
    
    # Create loan intent record
    expires_at = datetime.utcnow() + timedelta(seconds=config.INTENT_TTL_SECONDS)
    intent = crud.create_loan_intent(
        db,
        borrower_wallet=wallet,
        offer_id=request.offer_id,
        amount=offer["amount"],
        duration_days=offer["duration_days"],
        chosen_lender_wallet=offer["lender_wallet"],
        apr_bps=offer["apr_bps"],
        expires_at=expires_at,
        chosen_insurer_wallet=offer.get("insurer_wallet"),
        premium_bps=offer.get("premium_bps")
    )
    
    # Generate calldata (placeholder - actual ABI encoding needed)
    calldata = "0x" + "00" * 100
    
    # Delete offer from store (one-time use)
    offer_store.delete_offer(request.offer_id)
    
    return schemas.LoanIntentResponse(
        intent_id=str(intent.intent_id),
        chain_id=config.CHAIN_ID,
        to=config.LOAN_CONTRACT_ADDRESS,
        data=calldata,
        value="0",
        expires_at=expires_at
    )


@router.get("/me/loans", response_model=schemas.LoanListResponse)
def get_my_loans(
    status_filter: Optional[str] = Query(None, alias="status"),
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get borrower's loans."""
    loans = crud.get_loans_by_wallet(db, wallet, status=status_filter)
    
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


@router.get("/{loan_id}", response_model=schemas.LoanResponse)
def get_loan(
    loan_id: str,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db)
):
    """Get loan details."""
    loan = crud.get_loan(db, loan_id)
    if not loan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Loan not found"
        )
    
    # Check authorization (borrower, lender, or insurer)
    if loan.borrower_wallet.lower() != wallet and \
       loan.lender_wallet.lower() != wallet and \
       (loan.insurer_wallet and loan.insurer_wallet.lower() != wallet):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this loan"
        )
    
    return schemas.LoanResponse(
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
