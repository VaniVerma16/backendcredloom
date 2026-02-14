from fastapi import APIRouter, Depends, Query
from typing import Optional

from .. import schemas, crud
from ..deps import get_db

router = APIRouter(prefix="/defaults", tags=["defaults"])


@router.get("/wallet/{address}")
def get_defaults_by_wallet(
    address: str,
    db=Depends(get_db)
):
    """Get default history for a wallet from defaults_registry."""
    defaults = crud.get_defaults_by_wallet(db, address)
    
    return {
        "wallet": address,
        "default_count": len(defaults),
        "last_default_ts": defaults[0].default_ts.isoformat() if defaults else None,
        "defaults": [
            {
                "loan_id": d.loan_id,
                "principal": d.principal,
                "default_ts": d.default_ts.isoformat(),
                "tx_hash": d.tx_hash,
                "resolved": d.resolved
            }
            for d in defaults
        ]
    }


@router.get("/recent")
def get_recent_defaults(
    limit: int = Query(50, ge=1, le=500),
    db=Depends(get_db)
):
    """Get recent defaults from defaults_registry."""
    defaults = crud.get_recent_defaults(db, limit)
    
    return {
        "defaults": [
            {
                "loan_id": d.loan_id,
                "wallet": d.wallet,
                "principal": d.principal,
                "default_ts": d.default_ts.isoformat(),
                "tx_hash": d.tx_hash,
                "resolved": d.resolved
            }
            for d in defaults
        ]
    }


@router.get("/loan/{loan_id}")
def get_loan_default(
    loan_id: str,
    db=Depends(get_db)
):
    """Get default details for a specific loan from defaults_registry."""
    default_entry = crud.get_default_by_loan(db, loan_id)
    
    if not default_entry:
        return {"loan_id": loan_id, "status": "not_defaulted"}
    
    return {
        "loan_id": default_entry.loan_id,
        "wallet": default_entry.wallet,
        "principal": default_entry.principal,
        "default_ts": default_entry.default_ts.isoformat(),
        "tx_hash": default_entry.tx_hash,
        "resolved": default_entry.resolved,
        "resolution_ts": default_entry.resolution_ts.isoformat() if default_entry.resolution_ts else None
    }


@router.get("/stats")
def get_default_stats(db=Depends(get_db)):
    """Get default statistics from defaults_registry."""
    return crud.get_default_stats(db)


@router.get("/events/defaulted")
def get_default_events(
    limit: int = Query(50, ge=1, le=500),
    db=Depends(get_db)
):
    """Get default events."""
    events = crud.get_default_events(db, limit)
    
    return {
        "events": [
            {
                "loan_id": event.loan_id,
                "event_ts": event.event_ts.isoformat(),
                "tx_hash": event.tx_hash,
                "block_number": event.block_number,
                "payload": event.payload
            }
            for event in events
        ]
    }
