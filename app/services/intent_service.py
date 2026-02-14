from datetime import datetime, timedelta
from typing import Dict, Optional
import uuid

from ..config import (
    LOAN_CONTRACT_ADDRESS,
    LIQUIDITY_CONTRACT_ADDRESS,
    INTENT_TTL_SECONDS
)


# In-memory intent store (use Redis in production)
_intent_store: Dict[str, Dict] = {}


def create_loan_intent(
    offer_id: str,
    borrower_wallet: str,
    lender_wallet: str,
    amount: float,
    duration_days: int,
    apr_bps: int,
    insurer_wallet: Optional[str] = None,
    premium_bps: Optional[int] = None
) -> Dict:
    """
    Create a loan creation intent.
    Returns calldata for frontend to submit.
    """
    intent_id = str(uuid.uuid4())
    expires_at = datetime.utcnow() + timedelta(seconds=INTENT_TTL_SECONDS)
    
    # Generate calldata for LoanContract.createLoan(...)
    # This is a placeholder - actual ABI encoding depends on your contract
    function_signature = "createLoan(address,address,uint256,uint256,uint256,address,uint256)"
    
    # Encode parameters
    # Note: This is simplified - actual implementation needs proper ABI encoding
    # For now, return a placeholder calldata structure
    calldata = "0x" + "00" * 100  # Placeholder
    
    intent_data = {
        "intent_id": intent_id,
        "offer_id": offer_id,
        "borrower_wallet": borrower_wallet,
        "lender_wallet": lender_wallet,
        "insurer_wallet": insurer_wallet,
        "amount": amount,
        "duration_days": duration_days,
        "apr_bps": apr_bps,
        "premium_bps": premium_bps,
        "expires_at": expires_at,
        "calldata": calldata
    }
    
    _intent_store[intent_id] = intent_data
    
    return {
        "intent_id": intent_id,
        "chain_id": 1,  # From config
        "to": LOAN_CONTRACT_ADDRESS,
        "data": calldata,
        "value": "0",  # No ETH value needed for loan creation
        "expires_at": expires_at
    }


def create_deposit_intent(
    wallet: str,
    role: str,
    amount: float
) -> Dict:
    """Create a deposit intent for lender/insurer."""
    intent_id = str(uuid.uuid4())
    expires_at = datetime.utcnow() + timedelta(seconds=INTENT_TTL_SECONDS)
    
    # Generate calldata for Vault.deposit()
    calldata = "0x" + "00" * 100  # Placeholder
    
    intent_data = {
        "intent_id": intent_id,
        "wallet": wallet,
        "role": role,
        "amount": amount,
        "expires_at": expires_at
    }
    
    _intent_store[intent_id] = intent_data
    
    return {
        "intent_id": intent_id,
        "chain_id": 1,
        "to": LIQUIDITY_CONTRACT_ADDRESS,
        "data": calldata,
        "value": str(int(amount * 1e18)),  # Convert to wei
        "expires_at": expires_at
    }


def create_withdraw_intent(
    wallet: str,
    role: str,
    amount: float
) -> Dict:
    """Create a withdraw intent for lender/insurer."""
    intent_id = str(uuid.uuid4())
    expires_at = datetime.utcnow() + timedelta(seconds=INTENT_TTL_SECONDS)
    
    # Generate calldata for Vault.withdraw()
    calldata = "0x" + "00" * 100  # Placeholder
    
    intent_data = {
        "intent_id": intent_id,
        "wallet": wallet,
        "role": role,
        "amount": amount,
        "expires_at": expires_at
    }
    
    _intent_store[intent_id] = intent_data
    
    return {
        "intent_id": intent_id,
        "chain_id": 1,
        "to": LIQUIDITY_CONTRACT_ADDRESS,
        "data": calldata,
        "value": "0",
        "expires_at": expires_at
    }


def create_claim_default_intent(
    loan_id: str,
    lender_wallet: str
) -> Dict:
    """Create a claim default intent."""
    intent_id = str(uuid.uuid4())
    expires_at = datetime.utcnow() + timedelta(seconds=INTENT_TTL_SECONDS)
    
    # Generate calldata for LoanManager.claimDefault(loanId)
    calldata = "0x" + "00" * 100  # Placeholder
    
    intent_data = {
        "intent_id": intent_id,
        "loan_id": loan_id,
        "lender_wallet": lender_wallet,
        "expires_at": expires_at
    }
    
    _intent_store[intent_id] = intent_data
    
    return {
        "intent_id": intent_id,
        "chain_id": 1,
        "to": LOAN_CONTRACT_ADDRESS,
        "data": calldata,
        "value": "0",
        "expires_at": expires_at
    }


def get_intent(intent_id: str) -> Optional[Dict]:
    """Get intent data by ID."""
    return _intent_store.get(intent_id)
