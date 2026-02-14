"""
Chain event indexer service.
Subscribes to on-chain events and updates the database.
"""
from datetime import datetime
from typing import Dict, Optional

from .. import crud
from ..services import credit_engine


def process_loan_created_event(
    db,
    loan_id: str,
    borrower: str,
    lender: str,
    due_ts: datetime,
    grace_end_ts: datetime,
    principal: float,
    apr_bps: int,
    chain_id: int = 1,
    tx_hash: Optional[str] = None,
    block_number: Optional[int] = None,
    insurer: Optional[str] = None,
    premium_bps: Optional[int] = None
):
    """Process LoanCreated event."""
    # Create loan record
    loan_data = {
        "loan_id": loan_id,
        "chain_id": chain_id,
        "borrower_wallet": borrower.lower(),
        "lender_wallet": lender.lower(),
        "insurer_wallet": insurer.lower() if insurer else None,
        "principal": principal,
        "apr_bps": apr_bps,
        "premium_bps": premium_bps,
        "start_ts": datetime.utcnow(),
        "due_ts": due_ts,
        "grace_end_ts": grace_end_ts,
        "status": "active",
        "tx_create_hash": tx_hash
    }
    
    loan = crud.create_loan(db, loan_data)
    
    # Create loan event
    crud.create_loan_event(db, {
        "loan_id": loan_id,
        "type": "created",
        "block_number": block_number,
        "tx_hash": tx_hash,
        "event_ts": datetime.utcnow(),
        "payload": loan_data
    })
    
    # Update liquidity (lock lender funds)
    lender_liquidity = crud.get_liquidity_position(db, lender, "lender")
    if lender_liquidity:
        crud.create_or_update_liquidity(
            db,
            lender,
            "lender",
            lender_liquidity.amount_available - principal,
            lender_liquidity.amount_locked + principal
        )
    
    # Trigger credit recompute for borrower (optional)
    # credit_engine.recompute_credit_profile(db, borrower, reason="loan_event")
    
    return loan


def process_loan_repaid_event(
    db,
    loan_id: str,
    repaid_ts: datetime,
    tx_hash: Optional[str] = None,
    block_number: Optional[int] = None
):
    """Process LoanRepaid event."""
    loan = crud.get_loan(db, loan_id)
    if not loan:
        return None
    
    # Update loan status
    crud.update_loan_status(db, loan_id, "repaid", tx_hash)
    
    # Create loan event
    crud.create_loan_event(db, {
        "loan_id": loan_id,
        "type": "repaid",
        "block_number": block_number,
        "tx_hash": tx_hash,
        "event_ts": repaid_ts,
        "payload": {"repaid_at": repaid_ts.isoformat()}
    })
    
    # Update liquidity (unlock lender funds)
    lender_liquidity = crud.get_liquidity_position(db, loan.lender_wallet, "lender")
    if lender_liquidity:
        crud.create_or_update_liquidity(
            db,
            loan.lender_wallet,
            "lender",
            lender_liquidity.amount_available + loan.principal,
            lender_liquidity.amount_locked - loan.principal
        )
    
    # Trigger credit recompute for borrower
    credit_engine.recompute_credit_profile(db, loan.borrower_wallet, reason="loan_event")
    
    return loan


def process_loan_defaulted_event(
    db,
    loan_id: str,
    default_ts: datetime,
    tx_hash: Optional[str] = None,
    block_number: Optional[int] = None
):
    """Process LoanDefaulted event."""
    from datetime import timedelta
    from .. import config
    
    loan = crud.get_loan(db, loan_id)
    if not loan:
        return None
    
    # Update loan status
    crud.update_loan_status(db, loan_id, "defaulted", tx_hash)
    
    # Create loan event
    crud.create_loan_event(db, {
        "loan_id": loan_id,
        "type": "defaulted",
        "block_number": block_number,
        "tx_hash": tx_hash,
        "event_ts": default_ts,
        "payload": {"defaulted_at": default_ts.isoformat()}
    })
    
    # Write to defaults_registry
    crud.create_default_registry_entry(
        db,
        {
            "wallet": loan.borrower_wallet,
            "loan_id": loan_id,
            "chain_id": loan.chain_id,
            "principal": loan.principal,
            "default_ts": default_ts,
            "tx_hash": tx_hash,
        }
    )
    
    # Create risk_action (cooldown)
    cooldown_end = default_ts + timedelta(days=config.DEFAULT_COOLDOWN_DAYS)
    crud.create_risk_action(
        db,
        wallet=loan.borrower_wallet,
        action="cooldown",
        reason="loan_defaulted",
        starts_at=default_ts,
        ends_at=cooldown_end
    )
    
    # Trigger credit recompute for borrower
    credit_engine.recompute_credit_profile(db, loan.borrower_wallet, reason="loan_event")
    
    return loan


def process_lender_deposited_event(
    db,
    wallet: str,
    amount: float,
    tx_hash: Optional[str] = None,
    block_number: Optional[int] = None
):
    """Process LenderDeposited event."""
    position = crud.get_liquidity_position(db, wallet, "lender")
    if position:
        crud.create_or_update_liquidity(
            db,
            wallet,
            "lender",
            position.amount_available + amount,
            position.amount_locked
        )
    else:
        crud.create_or_update_liquidity(
            db,
            wallet,
            "lender",
            amount,
            0.0
        )
    
    return position


def process_insurer_deposited_event(
    db,
    wallet: str,
    amount: float,
    tx_hash: Optional[str] = None,
    block_number: Optional[int] = None
):
    """Process InsurerDeposited event."""
    position = crud.get_liquidity_position(db, wallet, "insurer")
    if position:
        crud.create_or_update_liquidity(
            db,
            wallet,
            "insurer",
            position.amount_available + amount,
            position.amount_locked
        )
    else:
        crud.create_or_update_liquidity(
            db,
            wallet,
            "insurer",
            amount,
            0.0
        )
    
    return position


def process_insurance_bound_event(
    db,
    loan_id: str,
    insurer: str,
    premium_bps: int,
    coverage_amount: float,
    tx_hash: Optional[str] = None,
    block_number: Optional[int] = None
):
    """Process InsuranceBound event."""
    loan = crud.get_loan(db, loan_id)
    if loan:
        # Update loan with insurer info
        crud.update_loan_fields(
            db,
            loan_id,
            {
                "insurer_wallet": insurer.lower(),
                "premium_bps": premium_bps,
            },
        )
    
    # Create loan event
    crud.create_loan_event(db, {
        "loan_id": loan_id,
        "type": "insurance_bound",
        "block_number": block_number,
        "tx_hash": tx_hash,
        "event_ts": datetime.utcnow(),
        "payload": {
            "insurer": insurer,
            "premium_bps": premium_bps,
            "coverage_amount": coverage_amount
        }
    })
    
    return loan


def process_insurance_payout_event(
    db,
    loan_id: str,
    amount: float,
    tx_hash: Optional[str] = None,
    block_number: Optional[int] = None
):
    """Process InsurancePayout event."""
    loan = crud.get_loan(db, loan_id)
    if not loan or not loan.insurer_wallet:
        return None
    
    # Create loan event
    crud.create_loan_event(db, {
        "loan_id": loan_id,
        "type": "payout",
        "block_number": block_number,
        "tx_hash": tx_hash,
        "event_ts": datetime.utcnow(),
        "payload": {"payout_amount": amount}
    })
    
    # Update insurer liquidity
    insurer_liquidity = crud.get_liquidity_position(db, loan.insurer_wallet, "insurer")
    if insurer_liquidity:
        crud.create_or_update_liquidity(
            db,
            loan.insurer_wallet,
            "insurer",
            insurer_liquidity.amount_available - amount,
            insurer_liquidity.amount_locked
        )
    
    return loan
