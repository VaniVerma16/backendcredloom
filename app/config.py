"""
Application configuration and tuning constants.

All values have reasonable development defaults and can be overridden
via environment variables. This keeps the app runnable out-of-the-box
while still being configurable for staging/production.
"""

import os
from typing import Dict, Any


def _int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _str_env(name: str, default: str) -> str:
    return os.getenv(name, default)


# --- Chain / contract configuration ---

CHAIN_ID: int = _int_env("CHAIN_ID", 1)

# Ethereum JSON-RPC endpoint used for ENS resolution (Tier 2).
ETH_RPC_URL: str = _str_env("ETH_RPC_URL", "")

# Human Passport / Gitcoin Passport scorer configuration (Tier 3).
PASSPORT_API_BASE: str = _str_env("PASSPORT_API_BASE", "https://api.passport.xyz")
PASSPORT_SCORER_ID: str = _str_env("PASSPORT_SCORER_ID", "")
PASSPORT_API_KEY: str = _str_env("PASSPORT_API_KEY", "")
PASSPORT_MIN_SCORE: float = _float_env("PASSPORT_MIN_SCORE", 15.0)


LOAN_CONTRACT_ADDRESS: str = _str_env(
    "LOAN_CONTRACT_ADDRESS",
    "0x" + "0" * 40,  # placeholder; override in real deployments
)

LIQUIDITY_CONTRACT_ADDRESS: str = _str_env(
    "LIQUIDITY_CONTRACT_ADDRESS",
    "0x" + "0" * 40,  # placeholder; override in real deployments
)


# --- APR / premium bounds (basis points) ---

APR_MIN_BPS: int = _int_env("APR_MIN_BPS", 300)      # 3%
APR_MAX_BPS: int = _int_env("APR_MAX_BPS", 3000)     # 30%

PREMIUM_MIN_BPS: int = _int_env("PREMIUM_MIN_BPS", 50)    # 0.5%
PREMIUM_MAX_BPS: int = _int_env("PREMIUM_MAX_BPS", 800)   # 8%


# --- JWT / auth configuration ---

JWT_SECRET: str = _str_env("JWT_SECRET", "dev-secret-change-me")
JWT_ALGO: str = _str_env("JWT_ALGO", "HS256")
JWT_TTL_SECONDS: int = _int_env("JWT_TTL_SECONDS", 60 * 60)  # 1 hour

NONCE_TTL_SECONDS: int = _int_env("NONCE_TTL_SECONDS", 5 * 60)  # 5 minutes


# --- Intent TTLs ---

INTENT_TTL_SECONDS: int = _int_env("INTENT_TTL_SECONDS", 15 * 60)  # 15 minutes


# --- Risk / credit configuration ---

DEFAULT_COOLDOWN_DAYS: int = _int_env("DEFAULT_COOLDOWN_DAYS", 30)

# Per-tier APR modifiers (basis points) used in matching_engine
TIER_MODIFIERS: Dict[int, int] = {
    1: _int_env("TIER1_MODIFIER_BPS", 400),
    2: _int_env("TIER2_MODIFIER_BPS", 200),
    3: _int_env("TIER3_MODIFIER_BPS", 0),
}

# Per-tier credit limits used in credit_engine
TIER_LIMITS: Dict[int, Dict[str, Any]] = {
    1: {
        "max_amount": _float_env("TIER1_MAX_AMOUNT", 500.0),
        "max_duration_days": _int_env("TIER1_MAX_DURATION_DAYS", 30),
        "grace_days": _int_env("TIER1_GRACE_DAYS", 2),
        "insurer_eligible": False,
    },
    2: {
        "max_amount": _float_env("TIER2_MAX_AMOUNT", 2_500.0),
        "max_duration_days": _int_env("TIER2_MAX_DURATION_DAYS", 90),
        "grace_days": _int_env("TIER2_GRACE_DAYS", 5),
        "insurer_eligible": True,
    },
    3: {
        "max_amount": _float_env("TIER3_MAX_AMOUNT", 10_000.0),
        "max_duration_days": _int_env("TIER3_MAX_DURATION_DAYS", 180),
        "grace_days": _int_env("TIER3_GRACE_DAYS", 7),
        "insurer_eligible": True,
    },
}

# Tier verification requirements (deterministic checks)
TIER_RULES: Dict[int, Dict[str, Any]] = {
    1: {
        "providers_required": [],
        "derived_required": [],
    },
    2: {
    "providers_required": ["ens>=1"],
    "derived_required": [],
    },
    3: {
        "providers_required": ["gitcoin_passport>=15"],
        "derived_required": [],
    },
}

