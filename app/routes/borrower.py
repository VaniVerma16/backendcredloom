from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, List
from uuid import uuid4
from datetime import datetime

from ..deps import get_db, get_current_wallet, require_active_profile
from .. import crud, schemas

router = APIRouter(prefix="/borrower", tags=["borrower"])

def _require_borrower_id_matches_token(db, wallet: str, borrower_id: int) -> None:
    user = crud.get_user_by_wallet(db, wallet)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if int(user.id) != int(borrower_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Borrower ID does not match token")

@router.post("/requestloan", response_model=schemas.BorrowerRequestLoanResponse)
def request_loan(
    request: schemas.BorrowerRequestLoanRequest,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db),
):
    credit_profile = require_active_profile(wallet, db)
    borrower = crud.get_user_by_wallet(db, wallet)
    if not borrower:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    amount = float(request.amount)
    if amount <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="amount must be > 0")

    option_rows = crud.get_matching_lender_options(db, amount=amount, borrower_score=credit_profile.credit_score)

    by_lender: Dict[int, Dict] = {}
    for row in option_rows:
        lender_id = int(row.get("lender_id"))
        lender_wallet = row.get("lender_wallet")
        lender_profile = row.get("lender_profiles") or {}

        if lender_id not in by_lender:
            by_lender[lender_id] = {
                "lender_id": lender_id,
                "lender_wallet": lender_wallet,
                "options": [],
            }

        by_lender[lender_id]["options"].append(
            schemas.LenderOptionOut(
                option_id=int(row.get("id")),
                duration_days=int(row.get("duration_days")),
                min_amount=float(row.get("min_amount")),
                amount_available=float(row.get("amount_available")),
                min_score=row.get("min_score"),
            )
        )

    lenders: List[schemas.LenderMatchOut] = []
    for _, data in by_lender.items():
        lenders.append(
            schemas.LenderMatchOut(
                lender_id=data["lender_id"],
                lender_wallet=data["lender_wallet"],
                options=data["options"],
            )
        )

    return schemas.BorrowerRequestLoanResponse(
        borrower_id=int(borrower.id),
        borrower_wallet=wallet,
        credit_score=credit_profile.credit_score,
        requested_amount=amount,
        lenders=lenders,
    )

@router.post("/selectloan", response_model=schemas.BorrowerSelectLoanResponse)
def select_loan(
    request: schemas.BorrowerSelectLoanRequest,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db),
):
    _require_borrower_id_matches_token(db, wallet, request.borrower_id)
    credit_profile = require_active_profile(wallet, db)

    loan_amt = float(request.loan_amt)
    if loan_amt <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="loan_amt must be > 0")

    duration = int(request.duration)
    option_id = int(request.option_id)

    option = crud.get_lender_option(db, option_id)
    if not option or not option.active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Option not found or inactive")

    if int(option.lender_id) != int(request.lender_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Option does not belong to lender")

    if int(option.duration_days) != duration:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Duration does not match option")

    if loan_amt < float(option.min_amount):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Requested amount below option min_amount")
    if loan_amt > float(option.amount_available or 0.0):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Requested amount exceeds option liquidity")

    lender_profile = crud.get_lender_profile(db, option.lender_wallet)
    lender_min_score = getattr(lender_profile, "min_score", None) if lender_profile else None
    if lender_min_score is not None:
        if int(credit_profile.credit_score or 0) < int(lender_min_score):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Borrower credit score too low")

    loan_id = uuid4().hex
    now = datetime.utcnow()
    loan_row = crud.create_loan(
        db,
        {
            "loan_id": loan_id,
            "borrower_id": int(request.borrower_id),
            "lender_id": int(request.lender_id),
            "selected_option_id": option_id,
            "borrower_wallet": wallet,
            "lender_wallet": option.lender_wallet,
            "principal": loan_amt,
            "duration_days": duration,
            "status": "selected",
            "created_at": now,
            "updated_at": now,
        },
    )

    updated_opt = crud.decrement_lender_option_liquidity(db, option_id, loan_amt)
    if not updated_opt:
        crud.update_loan_status(db, loan_id, "cancelled")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update lender option")

    return schemas.BorrowerSelectLoanResponse(loan_id=loan_row.loan_id, status=loan_row.status)

@router.get("/loans", response_model=schemas.BorrowerLoanListResponse)
def list_borrower_loans(
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db),
):
    borrower = crud.get_user_by_wallet(db, wallet)
    if not borrower:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    loans = crud.get_loans_by_borrower_id(db, int(borrower.id))
    out = [
        schemas.BorrowerLoanOut(
            loan_id=l.loan_id,
            borrower_id=getattr(l, "borrower_id", None),
            lender_id=getattr(l, "lender_id", None),
            borrower_wallet=l.borrower_wallet,
            lender_wallet=getattr(l, "lender_wallet", None),
            principal=float(l.principal or 0.0),
            duration_days=int(l.duration_days or 0),
            status=l.status,
            created_at=l.created_at,
        )
        for l in loans
    ]
    return schemas.BorrowerLoanListResponse(loans=out, total=len(out))

@router.get("/{loan_id}", response_model=schemas.BorrowerLoanOut)
def get_borrower_loan(
    loan_id: str,
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db),
):
    borrower = crud.get_user_by_wallet(db, wallet)
    if not borrower:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    loan = crud.get_borrower_loan(db, loan_id, int(borrower.id))
    if not loan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Loan not found")

    return schemas.BorrowerLoanOut(
        loan_id=loan.loan_id,
        borrower_id=getattr(loan, "borrower_id", None),
        lender_id=getattr(loan, "lender_id", None),
        borrower_wallet=loan.borrower_wallet,
        lender_wallet=getattr(loan, "lender_wallet", None),
        principal=float(loan.principal or 0.0),
        duration_days=int(loan.duration_days or 0),
        status=loan.status,
        created_at=loan.created_at,
    )
