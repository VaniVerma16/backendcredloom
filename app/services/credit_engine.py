from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

from .. import crud, config


def compute_credit_profile(
    db,
    wallet: str,
    tier: int,
    verifications: List[Any],
    loan_history: List[Any],
    borrower_features: Optional[Any] = None
) -> Dict:
    """
    Compute credit profile: score, risk_state, limits, grace_days, explanations.
    
    Returns:
        {
            "credit_score": int (300-900),
            "risk_points": int,
            "risk_state": str ("healthy", "restricted", "frozen"),
            "max_loan_amount": float,
            "max_duration_days": int,
            "grace_days": int,
            "explanations": List[str]
        }
    """
    explanations = []
    risk_points = 0
    base_score = 300
    
    # Tier base score
    tier_scores = {1: 300, 2: 500, 3: 700}
    base_score = tier_scores.get(tier, 300)
    
    # Verification bonuses
    verified_providers = [v for v in verifications if v.status == "verified" and v.score]
    if verified_providers:
        avg_verification_score = sum(v.score for v in verified_providers) / len(verified_providers)
        verification_bonus = min(100, int(avg_verification_score / 10))
        base_score += verification_bonus
        explanations.append(f"Verification bonus: +{verification_bonus} points")
    
    # Loan history analysis
    total_loans = len(loan_history)
    repaid_loans = len([l for l in loan_history if l.status == "repaid"])
    defaulted_loans = len([l for l in loan_history if l.status == "defaulted"])
    
    if total_loans > 0:
        repayment_rate = repaid_loans / total_loans
        default_rate = defaulted_loans / total_loans
        
        if repayment_rate >= 0.9:
            base_score += 50
            explanations.append("Excellent repayment history")
        elif repayment_rate >= 0.7:
            base_score += 25
            explanations.append("Good repayment history")
        elif repayment_rate < 0.5:
            risk_points += 30
            explanations.append("Low repayment rate")
        
        if default_rate > 0:
            risk_points += defaulted_loans * 50
            explanations.append(f"{defaulted_loans} default(s) on record")
        
        # Recent defaults (within cooldown period)
        cooldown_days = config.DEFAULT_COOLDOWN_DAYS
        recent_defaults = [
            l for l in loan_history
            if l.status == "defaulted" and l.updated_at
            and (datetime.utcnow() - l.updated_at).days < cooldown_days
        ]
        if recent_defaults:
            risk_points += len(recent_defaults) * 100
            explanations.append(f"{len(recent_defaults)} recent default(s) within cooldown")
    
    # Borrower features (on-chain signals)
    if borrower_features:
        # Wallet age bonus
        if borrower_features.wallet_age_days >= 365:
            base_score += 30
            explanations.append("Established wallet (>1 year)")
        elif borrower_features.wallet_age_days >= 180:
            base_score += 15
        
        # Transaction activity
        if borrower_features.tx_count_90d >= 50:
            base_score += 20
            explanations.append("High transaction activity")
        elif borrower_features.tx_count_90d < 10:
            risk_points += 10
            explanations.append("Low transaction activity")
        
        # Counterparty diversity
        if borrower_features.counterparty_diversity >= 20:
            base_score += 15
            explanations.append("High counterparty diversity")
    
    # Calculate final score (300-900 range)
    credit_score = max(300, min(900, base_score - risk_points))
    
    # Determine risk state
    if risk_points >= 200 or credit_score < 400:
        risk_state = "frozen"
        explanations.append("Account frozen due to high risk")
    elif risk_points >= 100 or credit_score < 500:
        risk_state = "restricted"
        explanations.append("Account restricted due to elevated risk")
    else:
        risk_state = "healthy"
    
    # Get tier limits
    tier_limits = config.TIER_LIMITS.get(tier, config.TIER_LIMITS[1])
    max_loan_amount = tier_limits["max_amount"]
    max_duration_days = tier_limits["max_duration_days"]
    grace_days = tier_limits["grace_days"]
    
    # Adjust limits based on score
    if credit_score >= 800:
        max_loan_amount *= 1.2
        max_duration_days = int(max_duration_days * 1.1)
    elif credit_score < 500:
        max_loan_amount *= 0.7
        max_duration_days = int(max_duration_days * 0.8)
    
    # If frozen, set limits to 0
    if risk_state == "frozen":
        max_loan_amount = 0.0
        max_duration_days = 0
    
    return {
        "credit_score": credit_score,
        "risk_points": risk_points,
        "risk_state": risk_state,
        "max_loan_amount": max_loan_amount,
        "max_duration_days": max_duration_days,
        "grace_days": grace_days,
        "explanations": explanations[:3]  # Top 3 reasons
    }


def recompute_credit_profile(db, wallet: str, reason: str = "manual") -> Dict:
    """Recompute and update credit profile for a wallet."""
    # Get current profile
    profile = crud.get_credit_profile(db, wallet)
    if not profile:
        profile = crud.create_credit_profile(db, wallet)
    
    tier = profile.tier
    
    # Get verifications
    verifications = crud.get_verifications_by_wallet(db, wallet)
    
    # Get loan history
    loan_history = crud.get_loans_by_wallet(db, wallet)
    
    # Get borrower features
    borrower_features = crud.get_borrower_features(db, wallet)
    
    # Compute new profile
    computed = compute_credit_profile(db, wallet, tier, verifications, loan_history, borrower_features)
    
    # Update database
    crud.update_credit_profile(
        db,
        wallet,
        credit_score=computed["credit_score"],
        risk_points=computed["risk_points"],
        risk_state=computed["risk_state"],
        max_loan_amount=computed["max_loan_amount"],
        max_duration_days=computed["max_duration_days"],
        grace_days=computed["grace_days"]
    )
    
    return computed
