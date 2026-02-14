"""
Temporary offer storage for matching quotes to intents.
In production, use Redis or DB with TTL.
"""
from typing import Dict, Optional
from datetime import datetime, timedelta
import uuid

from ..config import INTENT_TTL_SECONDS

# In-memory offer store (use Redis in production)
_offer_store: Dict[str, Dict] = {}


def store_offer(offer_data: Dict) -> str:
    """Store an offer and return offer_id."""
    offer_id = str(uuid.uuid4())
    expires_at = datetime.utcnow() + timedelta(seconds=INTENT_TTL_SECONDS)
    
    _offer_store[offer_id] = {
        **offer_data,
        "offer_id": offer_id,
        "expires_at": expires_at.timestamp()
    }
    
    return offer_id


def get_offer(offer_id: str) -> Optional[Dict]:
    """Get offer by ID. Returns None if expired or not found."""
    offer = _offer_store.get(offer_id)
    if not offer:
        return None
    
    # Check expiration
    if datetime.utcnow().timestamp() > offer["expires_at"]:
        del _offer_store[offer_id]
        return None
    
    return offer


def delete_offer(offer_id: str):
    """Delete an offer."""
    if offer_id in _offer_store:
        del _offer_store[offer_id]
