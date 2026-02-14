from __future__ import annotations

import hashlib
import json
from fastapi import APIRouter, Depends, HTTPException, status, Path

from ..deps import get_db, get_current_wallet
from .. import schemas, crud, config


router = APIRouter(tags=["tiers"])


def _require_username_matches_wallet(db, wallet: str, username: str):
    user = crud.get_user_by_wallet(db, wallet)
    if not user or not getattr(user, "username", None):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.username != username:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Username does not match token")
    return user


@router.post("/{username}/tier2", response_model=schemas.ENSVerifyResponse)
def verify_tier2_ens(
    request: schemas.ENSVerifyRequest,
    username: str = Path(..., description="Username (must match JWT user)"),
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db),
):
    """
    Tier 2: accept any ENS-like string (no chain resolution).
    Stores the string and marks provider 'ens' as verified.
    """
    _require_username_matches_wallet(db, wallet, username)

    ens_name = (request.ens_name or "").strip()

    # Minimal validation: non-empty
    if not ens_name:
        return schemas.ENSVerifyResponse(verified=False, ens_name=ens_name, resolved_address=None)

    # Store in profile (additional_data) + mark verification as verified
    profile = crud.get_profile(db, wallet)
    if profile:
        user_id = profile.user_id
    else:
        user = crud.get_user_by_wallet(db, wallet)
        user_id = user.id if user else None

    if user_id:
        crud.create_or_update_profile(
            db,
            wallet,
            user_id,
            tier=2,
            additional_data={"ens_name": ens_name, "ens_unverified": True},
        )

    proof = hashlib.sha256(json.dumps({"ens_name": ens_name}).encode("utf-8")).hexdigest()
    crud.upsert_verification_by_wallet_provider(
        db,
        wallet,
        provider="ens",
        status="verified",
        proof_hash=proof,
        score=1.0,
    )

    return schemas.ENSVerifyResponse(verified=True, ens_name=ens_name, resolved_address=None)


@router.post("/{username}/tier3", response_model=schemas.PassportVerifyResponse)
def verify_tier3_passport(
    request: schemas.PassportVerifyRequest,
    username: str = Path(..., description="Username (must match JWT user)"),
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db),
):
    """Tier 3: accept any passport string (no external verification)."""
    _require_username_matches_wallet(db, wallet, username)

    passport_number = (request.passport_number or "").strip()
    if not passport_number:
        return schemas.PassportVerifyResponse(
            verified=False,
            provider="gitcoin",
            score=None,
            threshold=None,
        )

    # Always verified (string-only mode)
    verified = True

    # store on profile.meta (NOT additional_data)
    profile = crud.get_profile(db, wallet)
    if profile:
        user_id = profile.user_id
    else:
        user = crud.get_user_by_wallet(db, wallet)
        user_id = user.id if user else None

    if user_id:
        crud.create_or_update_profile(
            db,
            wallet,
            user_id,
            tier=3,
            additional_data={"passport_number": passport_number},
        )

    proof = hashlib.sha256(
        json.dumps(
            {"wallet": wallet, "passport_number": passport_number},
            sort_keys=True
        ).encode("utf-8")
    ).hexdigest()

    crud.upsert_verification_by_wallet_provider(
        db,
        wallet,
        provider="gitcoin",
        status="verified",
        proof_hash=proof,
        score=None,
    )

    return schemas.PassportVerifyResponse(
        verified=True,
        provider="gitcoin",
        score=None,
        threshold=None,
    )

    
@router.get("/me/tier-status", response_model=schemas.TierStatusResponse)
def get_tier_status(
    wallet: str = Depends(get_current_wallet),
    db=Depends(get_db),
):
    """
    Returns full tier + verification status for logged-in user.
    """

    user = crud.get_user_by_wallet(db, wallet)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    profile = crud.get_profile(db, wallet)
    tier = profile.tier if profile and profile.tier else 1

    # ---- Tier 2 (ENS) ----
    ens_ver = crud.get_verification_by_wallet_provider(db, wallet, "ens")
    tier2_status = {
        "ens_verified": bool(ens_ver and ens_ver.status == "verified"),
        "ens_name": None
    }

    # ---- Tier 3 (Passport) ----
    passport_ver = crud.get_verification_by_wallet_provider(db, wallet, "gitcoin")
    tier3_status = {
        "passport_verified": bool(passport_ver and passport_ver.status == "verified"),
        "score": passport_ver.score if passport_ver else None,
        "threshold": float(config.PASSPORT_MIN_SCORE)
    }

    return schemas.TierStatusResponse(
        username=user.username,
        wallet=wallet,
        tier=tier,
        tier2=tier2_status,
        tier3=tier3_status
    )


    return schemas.PassportVerifyResponse(verified=verified, score=score, threshold=threshold)
