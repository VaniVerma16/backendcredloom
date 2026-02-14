"""
Keeper service - monitors loans for defaults.
Periodically checks for loans past grace end and marks them as defaulted.
"""
from datetime import datetime

from .. import crud
from ..supabase_client import get_supabase_client
from .indexer import process_loan_defaulted_event


def check_and_mark_defaults(db=None):
    """
    Check for loans past grace_end_ts and mark as defaulted.
    Should be run periodically (e.g., via cron or background task).
    """
    if db is None:
        db = get_supabase_client()

    try:
        # Find active loans past grace_end_ts
        now = datetime.utcnow()
        overdue_loans = crud.get_overdue_loans(db, now)
        
        defaulted_count = 0
        for loan in overdue_loans:
            # Mark as defaulted
            crud.update_loan_status(db, loan.loan_id, "defaulted", None)
            
            # Create default event
            process_loan_defaulted_event(
                db,
                loan.loan_id,
                now,
                None,  # tx_hash
                None   # block_number
            )
            
            defaulted_count += 1
        
        return {
            "checked_at": now.isoformat(),
            "overdue_loans_found": len(overdue_loans),
            "marked_defaulted": defaulted_count
        }
    finally:
        # Supabase client doesn't need closing
        pass


# For running as a scheduled task
if __name__ == "__main__":
    result = check_and_mark_defaults()
    print(f"Keeper run: {result}")
