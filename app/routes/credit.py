from fastapi import APIRouter, Depends

from .. import schemas
from ..deps import get_db
from ..services import credit_engine

router = APIRouter(prefix="/credit", tags=["credit"])


@router.post("/recompute", response_model=schemas.CreditRecomputeResponse)
def recompute_credit(
    request: schemas.CreditRecomputeRequest,
    db=Depends(get_db)
):
    """Trigger credit profile recomputation."""
    result = credit_engine.recompute_credit_profile(
        db,
        request.wallet,
        reason=request.reason
    )
    
    return schemas.CreditRecomputeResponse(
        wallet=request.wallet,
        credit_score=result["credit_score"],
        risk_state=result["risk_state"],
        max_loan_amount=result["max_loan_amount"],
        max_duration_days=result["max_duration_days"],
        grace_days=result["grace_days"],
        explanations=result["explanations"]
    )
