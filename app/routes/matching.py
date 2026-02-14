from fastapi import APIRouter, Depends

from .. import schemas
from ..deps import get_db
from ..services import matching_engine

router = APIRouter(prefix="/match", tags=["matching"])


@router.post("/quotes", response_model=schemas.QuoteResponse)
def match_quotes(
    request: schemas.MatchQuoteRequest,
    db=Depends(get_db)
):
    """Internal matching engine endpoint."""
    offers = matching_engine.get_quotes(
        db=db,
        borrower_wallet=request.borrower_wallet,
        score=request.score,
        amount=request.amount,
        duration_days=request.duration_days,
        prefer_insured=request.prefer_insured
    )
    
    offer_dicts = [offer.to_dict(request.amount) for offer in offers]
    
    return schemas.QuoteResponse(offers=offer_dicts)
