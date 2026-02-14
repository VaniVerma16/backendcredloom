from fastapi import APIRouter, Depends, HTTPException, status

from .. import crud
from ..deps import get_db

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/risk/freeze")
def freeze_wallet(
    wallet: str,
    reason: str = "Admin freeze",
    db=Depends(get_db)
):
    """Freeze a wallet (admin only - add auth in production)."""
    from datetime import datetime
    
    profile = crud.get_credit_profile(db, wallet)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Credit profile not found"
        )
    
    # Update credit profile
    crud.update_credit_profile(db, wallet, risk_state="frozen")
    
    # Create risk_action
    crud.create_risk_action(
        db,
        wallet=wallet,
        action="frozen",
        reason=reason,
        starts_at=datetime.utcnow(),
        ends_at=None  # Indefinite until unfrozen
    )
    
    return {"wallet": wallet, "status": "frozen", "reason": reason}


@router.post("/risk/unfreeze")
def unfreeze_wallet(
    wallet: str,
    db=Depends(get_db)
):
    """Unfreeze a wallet (admin only - add auth in production)."""
    from datetime import datetime
    
    profile = crud.get_credit_profile(db, wallet)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Credit profile not found"
        )
    
    # End active frozen risk_actions
    active_actions = crud.get_active_risk_actions(db, wallet)
    for action in active_actions:
        if action.action == "frozen":
            crud.end_risk_action(db, action.id, datetime.utcnow())
    
    # Recompute credit profile to determine appropriate risk state
    from ..services import credit_engine
    credit_engine.recompute_credit_profile(db, wallet, reason="admin_unfreeze")
    
    return {"wallet": wallet, "status": "unfrozen"}
