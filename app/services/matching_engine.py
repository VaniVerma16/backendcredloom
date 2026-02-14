from typing import List, Dict
import uuid

from .. import crud, config


class Offer:
    def __init__(
        self,
        lender_wallet: str,
        apr_bps: int,
        duration_days: int,
        grace_days: int,
        insurer_wallet: str = None,
        premium_bps: int = None,
        required_collateral: float = None
    ):
        self.offer_id = str(uuid.uuid4())
        self.lender_wallet = lender_wallet
        self.apr_bps = apr_bps
        self.duration_days = duration_days
        self.grace_days = grace_days
        self.insurer_wallet = insurer_wallet
        self.premium_bps = premium_bps
        self.insured_available = insurer_wallet is not None
        self.required_collateral = required_collateral
    
    def calculate_total_payback(self, principal: float) -> float:
        """Calculate total payback amount including APR and premium."""
        interest = principal * (self.apr_bps / 10000) * (self.duration_days / 365)
        premium = 0.0
        if self.premium_bps:
            premium = principal * (self.premium_bps / 10000)
        return principal + interest + premium
    
    def to_dict(self, principal: float) -> Dict:
        """Convert to dictionary for API response."""
        return {
            "offer_id": self.offer_id,
            "lender_wallet": self.lender_wallet,
            "apr_bps": self.apr_bps,
            "duration_days": self.duration_days,
            "insured_available": self.insured_available,
            "insurer_wallet": self.insurer_wallet,
            "premium_bps": self.premium_bps,
            "grace_days": self.grace_days,
            "required_collateral": self.required_collateral,
            "estimated_total_payback": self.calculate_total_payback(principal)
        }


def get_quotes(
    db,
    borrower_wallet: str,
    score: int,
    amount: float,
    duration_days: int,
    prefer_insured: bool = False
) -> List[Offer]:
    """
    Match borrower request with eligible lenders and insurers.
    Returns ranked list of offers.
    
    Eligibility checks per spec:
    - Borrower status not frozen
    - Borrower not in active cooldown
    - Borrower tier requirements met
    - Amount <= max allowed for tier
    - Duration <= max allowed for tier
    - Lender filters (active, min_tier, min_score, max_amount, max_duration, liquidity)
    - Insurer filters (active, min_tier, min_score, reserve, premium bounds)
    """
    offers = []
    
    # Get credit profile to check risk state and tier
    credit_profile = crud.get_credit_profile(db, borrower_wallet)
    if not credit_profile:
        return []
    
    borrower_tier = credit_profile.tier
    
    # Check if frozen
    if credit_profile.risk_state == "frozen":
        return []
    
    # Check for active cooldown/restrictions
    if crud.has_active_cooldown(db, borrower_wallet):
        return []
    
    # Check tier limits
    tier_limits = config.TIER_LIMITS.get(borrower_tier, config.TIER_LIMITS[1])
    if amount > tier_limits["max_amount"]:
        return []
    if duration_days > tier_limits["max_duration_days"]:
        return []
    
    # Get active lenders
    lenders = crud.get_active_lenders(db)
    
    # Filter eligible lenders
    eligible_lenders = []
    for lender in lenders:
        # Lender must be active (already filtered)
        
        # Check tier requirement
        if borrower_tier < lender.min_tier:
            continue
        
        # Check score requirement (if set)
        if lender.min_score is not None and score < lender.min_score:
            continue
        
        # Check duration
        if duration_days > lender.max_duration_days:
            continue
        
        # Check amount
        if amount > lender.max_amount_per_loan:
            continue
        
        # Check liquidity
        liquidity = crud.get_liquidity_position(db, lender.wallet, "lender")
        if liquidity and liquidity.amount_available < amount:
            continue
        
        eligible_lenders.append(lender)
    
    # Get active insurers if insurance is preferred or required
    insurers = []
    if prefer_insured or any(l.insurance_required for l in eligible_lenders):
        all_insurers = crud.get_active_insurers(db)
        for insurer in all_insurers:
            # Check tier requirement
            if borrower_tier < insurer.min_tier:
                continue
            
            # Check score requirement (if set)
            if insurer.min_score is not None and score < insurer.min_score:
                continue
            
            # Check coverage amount
            if amount > insurer.max_coverage_amount:
                continue
            
            # Check premium bounds
            if insurer.premium_bps < config.PREMIUM_MIN_BPS or insurer.premium_bps > config.PREMIUM_MAX_BPS:
                continue
            
            # Check insurer liquidity
            insurer_liquidity = crud.get_liquidity_position(db, insurer.wallet, "insurer")
            if insurer_liquidity and insurer_liquidity.amount_available >= amount:
                insurers.append(insurer)
    
    # Check if borrower tier allows insurance
    insurer_eligible = tier_limits.get("insurer_eligible", False)
    
    # Generate offers
    for lender in eligible_lenders:
        # Calculate APR: lender.base_apr_bps + tier_modifier + risk_modifier
        tier_modifier = config.TIER_MODIFIERS.get(borrower_tier, 400)
        base_apr = lender.base_apr_bps + tier_modifier
        
        # Adjust APR based on score (better score = lower APR)
        score_adjustment = max(0, (900 - score) // 10)  # 0-60 bps adjustment
        apr_bps = base_apr - score_adjustment  # Better score reduces APR
        
        # Enforce bounds
        apr_bps = max(config.APR_MIN_BPS, min(config.APR_MAX_BPS, apr_bps))
        
        # Get grace days from credit profile
        grace_days = credit_profile.grace_days
        
        # Find matching insurer if needed
        insurer_wallet = None
        premium_bps = None
        
        if lender.insurance_required or (prefer_insured and insurer_eligible):
            # Find best insurer (lowest premium)
            best_insurer = None
            best_premium = float('inf')
            
            for insurer in insurers:
                if insurer.premium_bps < best_premium:
                    best_insurer = insurer
                    best_premium = insurer.premium_bps
            
            if best_insurer:
                insurer_wallet = best_insurer.wallet
                premium_bps = best_insurer.premium_bps
                # Ensure premium is within bounds
                premium_bps = max(config.PREMIUM_MIN_BPS, min(config.PREMIUM_MAX_BPS, premium_bps))
        
        offer = Offer(
            lender_wallet=lender.wallet,
            apr_bps=apr_bps,
            duration_days=min(duration_days, lender.max_duration_days),
            grace_days=grace_days,
            insurer_wallet=insurer_wallet,
            premium_bps=premium_bps,
            required_collateral=None  # Can be added later
        )
        
        offers.append(offer)
    
    # Rank offers: lowest APR first, then longest duration, then insured preference
    offers.sort(key=lambda o: (
        o.apr_bps,
        -o.duration_days,  # Negative for descending
        not o.insured_available  # Insured first
    ))
    
    return offers
