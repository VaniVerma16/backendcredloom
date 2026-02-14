"""
Tier eligibility checking service.
Validates if a wallet meets requirements for a given tier.
"""
from typing import List, Dict, Optional, Any
from datetime import datetime

from .. import crud, config


def check_derived_requirement(
    requirement: str,
    borrower_features: Optional[Any]
) -> bool:
    """
    Check a derived requirement like "wallet_age_days>=30" or "tx_count_90d>=20".
    Returns True if requirement is met.
    """
    if not borrower_features:
        return False
    
    if ">=" in requirement:
        field, value_str = requirement.split(">=")
        field = field.strip()
        value = int(value_str.strip())
        
        if hasattr(borrower_features, field):
            actual_value = getattr(borrower_features, field)
            return actual_value >= value
    
    return False


def check_provider_requirement(
    requirement: str,
    verifications: List[Any]
) -> bool:
    """
    Check a provider requirement like "gitcoin_passport>=15".
    Returns True if requirement is met.
    """
    if ">=" in requirement:
        provider, score_str = requirement.split(">=")
        provider = provider.strip().replace("_passport", "")  # "gitcoin_passport" -> "gitcoin"
        required_score = float(score_str.strip())
        
        for v in verifications:
            if v.provider.lower() == provider.lower() and v.status == "verified":
                if v.score is not None and v.score >= required_score:
                    return True
    
    return False


def check_tier_eligibility(
    db,
    wallet: str,
    target_tier: int
) -> Dict:
    """
    Check if wallet meets requirements for target_tier.
    
    Returns:
        {
            "eligible": bool,
            "missing_requirements": List[str],
            "met_requirements": List[str]
        }
    """
    if target_tier not in [1, 2, 3]:
        return {
            "eligible": False,
            "missing_requirements": ["Invalid tier"],
            "met_requirements": []
        }
    
    tier_rules = config.TIER_RULES.get(target_tier, config.TIER_RULES[1])
    missing = []
    met = []
    
    # Check derived requirements
    for req in tier_rules.get("derived_required", []):
        borrower_features = crud.get_borrower_features(db, wallet)
        if check_derived_requirement(req, borrower_features):
            met.append(f"derived:{req}")
        else:
            missing.append(f"derived:{req}")
    
    # Check provider requirements
    for req in tier_rules.get("providers_required", []):
        verifications = crud.get_verifications_by_wallet(db, wallet)
        if check_provider_requirement(req, verifications):
            met.append(f"provider:{req}")
        else:
            missing.append(f"provider:{req}")
    
    eligible = len(missing) == 0
    
    return {
        "eligible": eligible,
        "missing_requirements": missing,
        "met_requirements": met
    }


def get_tier_requirements_summary(db, wallet: str, target_tier: int) -> Dict:
    """Get human-readable summary of what's needed for a tier."""
    eligibility = check_tier_eligibility(db, wallet, target_tier)
    tier_rules = config.TIER_RULES.get(target_tier, config.TIER_RULES[1])
    
    requirements = []
    
    # Derived requirements
    for req in tier_rules.get("derived_required", []):
        if f"derived:{req}" in eligibility["missing_requirements"]:
            requirements.append({
                "type": "derived",
                "requirement": req,
                "met": False,
                "description": f"On-chain signal: {req}"
            })
        else:
            requirements.append({
                "type": "derived",
                "requirement": req,
                "met": True,
                "description": f"On-chain signal: {req}"
            })
    
    # Provider requirements
    for req in tier_rules.get("providers_required", []):
        if f"provider:{req}" in eligibility["missing_requirements"]:
            provider = req.split(">=")[0].replace("_passport", "")
            requirements.append({
                "type": "provider",
                "requirement": req,
                "met": False,
                "description": f"Verification from {provider} provider"
            })
        else:
            requirements.append({
                "type": "provider",
                "requirement": req,
                "met": True,
                "description": f"Verification from {provider} provider"
            })
    
    return {
        "tier": target_tier,
        "eligible": eligibility["eligible"],
        "requirements": requirements
    }
