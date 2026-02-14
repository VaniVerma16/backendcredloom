from __future__ import annotations

from datetime import datetime
from typing import Optional, List, Dict, Any

from supabase import Client

from . import config


class Row:
    def __init__(self, data: Dict[str, Any]):
        object.__setattr__(self, "_data", data or {})

    def __getattr__(self, name: str):
        if name in self._data:
            return _maybe_parse_datetime(self._data.get(name))
        raise AttributeError(name)

    def __setattr__(self, name: str, value: Any):
        self._data[name] = value

    def get(self, key: str, default: Any = None):
        return self._data.get(key, default)

    def to_dict(self) -> Dict[str, Any]:
        return dict(self._data)


def _maybe_parse_datetime(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return value
    return value


def _serialize_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _serialize_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    return {k: _serialize_value(v) for k, v in payload.items()}


def _row(data: Optional[Dict[str, Any]]) -> Optional[Row]:
    if not data:
        return None
    return Row(data)


def _rows(data_list: Optional[List[Dict[str, Any]]]) -> List[Row]:
    return [Row(item) for item in (data_list or [])]


def _select_one(table, filters: Dict[str, Any]) -> Optional[Row]:
    query = table.select("*")
    for key, value in filters.items():
        query = query.eq(key, value)
    result = query.limit(1).execute()
    data = result.data[0] if result.data else None
    return _row(data)


def _select_many(table, filters: Dict[str, Any], order_by: Optional[str] = None, desc: bool = False, limit: Optional[int] = None) -> List[Row]:
    query = table.select("*")
    for key, value in filters.items():
        query = query.eq(key, value)
    if order_by:
        query = query.order(order_by, desc=desc)
    if limit is not None:
        query = query.limit(limit)
    result = query.execute()
    return _rows(result.data)


def _insert(table, payload: Dict[str, Any]) -> Optional[Row]:
    result = table.insert(_serialize_payload(payload)).execute()
    data = result.data[0] if result.data else None
    return _row(data)


def _update(table, filters: Dict[str, Any], payload: Dict[str, Any]) -> Optional[Row]:
    query = table.update(_serialize_payload(payload))
    for key, value in filters.items():
        query = query.eq(key, value)
    result = query.execute()
    data = result.data[0] if result.data else None
    return _row(data)


def _upsert(table, payload: Dict[str, Any], on_conflict: Optional[str] = None) -> Optional[Row]:
    if on_conflict:
        result = table.upsert(_serialize_payload(payload), on_conflict=on_conflict).execute()
    else:
        result = table.upsert(_serialize_payload(payload)).execute()
    data = result.data[0] if result.data else None
    return _row(data)


# --- Users and wallets ---


def get_user_by_wallet(db: Client, wallet: str) -> Optional[Row]:
    return _select_one(db.table("users"), {"primary_wallet": wallet.lower()})


def get_user_by_username(db: Client, username: str) -> Optional[Row]:
    return _select_one(db.table("users"), {"username": username})


def create_user(db: Client, wallet: str) -> Row:
    payload = {
        "primary_wallet": wallet.lower(),
        "created_at": datetime.utcnow(),
        "status": "active",
    }
    return _insert(db.table("users"), payload)


def create_user_with_credentials(db: Client, username: str, password_hash: str, wallet: str) -> Row:
    payload = {
        "primary_wallet": wallet.lower(),
        "username": username,
        "password_hash": password_hash,
        "created_at": datetime.utcnow(),
        "status": "active",
    }
    user = _insert(db.table("users"), payload)
    create_or_update_wallet(db, wallet, user.id, chain_id=config.CHAIN_ID)
    return user


def get_or_create_user(db: Client, wallet: str) -> Row:
    user = get_user_by_wallet(db, wallet)
    if not user:
        user = create_user(db, wallet)
    create_or_update_wallet(db, wallet, user.id, chain_id=config.CHAIN_ID)
    return user


def get_wallet(db: Client, wallet: str) -> Optional[Row]:
    return _select_one(db.table("wallets"), {"wallet": wallet.lower()})


def create_or_update_wallet(db: Client, wallet: str, user_id: str, chain_id: int = 1) -> Row:
    now = datetime.utcnow()
    existing = get_wallet(db, wallet)
    if existing:
        return _update(db.table("wallets"), {"wallet": wallet.lower()}, {"last_seen_ts": now})

    payload = {
        "wallet": wallet.lower(),
        "user_id": user_id,
        "chain_id": chain_id,
        "first_seen_ts": now,
        "last_seen_ts": now,
    }
    return _insert(db.table("wallets"), payload)


# --- Profiles ---


def get_profile(db: Client, wallet: str) -> Optional[Row]:
    return _select_one(db.table("profiles"), {"wallet": wallet.lower()})


def create_or_update_profile(
    db: Client,
    wallet: str,
    user_id: str,
    tier: Optional[int] = None,
    display_handle: Optional[str] = None,
    country_code: Optional[str] = None,
    additional_data: Optional[dict] = None,
) -> Row:
    now = datetime.utcnow()
    existing = get_profile(db, wallet)
    if not existing:
        payload = {
            "wallet": wallet.lower(),
            "user_id": user_id,
            "tier": tier or 1,
            "tier_selected_at": now,
            "display_handle": display_handle,
            "country_code": country_code,
            "meta": additional_data,
            "updated_at": now,
        }
        return _insert(db.table("profiles"), payload)

    payload: Dict[str, Any] = {"updated_at": now}
    if tier is not None and tier != existing.tier:
        payload["tier"] = tier
        payload["tier_selected_at"] = now
    if display_handle is not None:
        payload["display_handle"] = display_handle
    if country_code is not None:
        payload["country_code"] = country_code
    if additional_data is not None:
        current = existing.get("meta") or {}
        current.update(additional_data)
        payload["meta"] = current

    return _update(db.table("profiles"), {"wallet": wallet.lower()}, payload)


# --- Verifications ---


def create_verification(db: Client, wallet: str, provider: str) -> Row:
    payload = {
        "wallet": wallet.lower(),
        "provider": provider,
        "status": "pending",
        "created_at": datetime.utcnow(),
    }
    return _insert(db.table("verifications"), payload)

def get_verification_by_wallet_provider(db: Client, wallet: str, provider: str) -> Optional[Row]:
    return _select_one(
        db.table("verifications"),
        {"wallet": wallet.lower(), "provider": provider}
    )


def upsert_verification_by_wallet_provider(
    db: Client,
    wallet: str,
    provider: str,
    status: str,
    proof_hash: Optional[str] = None,
    score: Optional[float] = None,
    expires_at: Optional[datetime] = None
) -> Row:
    existing = get_verification_by_wallet_provider(db, wallet, provider)
    if not existing:
        v = create_verification(db, wallet, provider)
        updated = update_verification(db, str(v.id), status=status, proof_hash=proof_hash, score=score, expires_at=expires_at)
        return updated or v
    updated = update_verification(db, str(existing.id), status=status, proof_hash=proof_hash, score=score, expires_at=expires_at)
    return updated or existing


def get_verifications(db: Client, wallet: str) -> List[Row]:
    return _select_many(
        db.table("verifications"),
        {"wallet": wallet.lower()},
        order_by="created_at",
        desc=True,
    )


def get_active_verification(db: Client, wallet: str, provider: str) -> Optional[Row]:
    now = datetime.utcnow().isoformat()
    table = db.table("verifications")
    query = table.select("*")
    query = query.eq("wallet", wallet.lower()).eq("provider", provider).eq("status", "verified")
    query = query.or_(f"expires_at.is.null,expires_at.gt.{now}")
    result = query.order("verified_at", desc=True).limit(1).execute()
    data = result.data[0] if result.data else None
    return _row(data)


def update_verification(
    db: Client,
    verification_id: str,
    status: str,
    proof_hash: Optional[str] = None,
    score: Optional[float] = None,
    expires_at: Optional[datetime] = None
) -> Optional[Row]:
    payload: Dict[str, Any] = {"status": status}
    if proof_hash is not None:
        payload["proof_hash"] = proof_hash
    if score is not None:
        payload["score"] = score
    if expires_at is not None:
        payload["expires_at"] = expires_at
    if status == "verified":
        payload["verified_at"] = datetime.utcnow()
    return _update(db.table("verifications"), {"id": verification_id}, payload)


# --- Borrower features ---


def get_borrower_features(db: Client, wallet: str) -> Optional[Row]:
    return _select_one(db.table("borrower_features"), {"wallet": wallet.lower()})


def create_or_update_borrower_features(db: Client, wallet: str, **kwargs) -> Row:
    existing = get_borrower_features(db, wallet)
    payload = dict(kwargs)
    payload["updated_at"] = datetime.utcnow()
    if existing:
        return _update(db.table("borrower_features"), {"wallet": wallet.lower()}, payload)

    payload["wallet"] = wallet.lower()
    return _insert(db.table("borrower_features"), payload)


# --- Credit profiles ---


def get_credit_profile(db: Client, wallet: str) -> Optional[Row]:
    return _select_one(db.table("credit_profiles"), {"wallet": wallet.lower()})


def create_credit_profile(db: Client, wallet: str, tier: int = 1) -> Row:
    payload = {
        "wallet": wallet.lower(),
        "tier": tier,
        "credit_score": 600,
        "risk_points": 0,
        "risk_state": "healthy",
        "max_loan_amount": 0.0,
        "max_duration_days": 0,
        "grace_days": 0,
        "updated_at": datetime.utcnow(),
    }
    return _insert(db.table("credit_profiles"), payload)


def update_credit_profile(
    db: Client,
    wallet: str,
    tier: Optional[int] = None,
    credit_score: Optional[int] = None,
    risk_points: Optional[int] = None,
    risk_state: Optional[str] = None,
    max_loan_amount: Optional[float] = None,
    max_duration_days: Optional[int] = None,
    grace_days: Optional[int] = None
) -> Row:
    profile = get_credit_profile(db, wallet)
    if not profile:
        profile = create_credit_profile(db, wallet, tier=tier or 1)

    payload: Dict[str, Any] = {"updated_at": datetime.utcnow()}
    if tier is not None:
        payload["tier"] = int(tier)
    if credit_score is not None:
        payload["credit_score"] = int(credit_score)
    if risk_points is not None:
        payload["risk_points"] = int(risk_points)
    if risk_state is not None:
        payload["risk_state"] = risk_state
    if max_loan_amount is not None:
        payload["max_loan_amount"] = float(max_loan_amount)
    if max_duration_days is not None:
        payload["max_duration_days"] = int(max_duration_days)
    if grace_days is not None:
        payload["grace_days"] = int(grace_days)

    return _update(db.table("credit_profiles"), {"wallet": wallet.lower()}, payload)


# --- Lenders and insurers ---


def get_lender_profile(db: Client, wallet: str) -> Optional[Row]:
    return _select_one(db.table("lender_profiles"), {"wallet": wallet.lower()})


def create_lender_profile(db: Client, wallet: str) -> Row:
    payload = {
        "wallet": wallet.lower(),
        "active": True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }
    return _insert(db.table("lender_profiles"), payload)


def update_lender_profile(db: Client, wallet: str, **kwargs) -> Row:
    existing = get_lender_profile(db, wallet)
    if not existing:
        existing = create_lender_profile(db, wallet)
    payload: Dict[str, Any] = {"updated_at": datetime.utcnow()}
    for key, value in kwargs.items():
        if value is None:
            continue
        payload[key] = value
    return _update(db.table("lender_profiles"), {"wallet": wallet.lower()}, payload)


def get_insurer_profile(db: Client, wallet: str) -> Optional[Row]:
    return _select_one(db.table("insurer_profiles"), {"wallet": wallet.lower()})


def create_insurer_profile(db: Client, wallet: str) -> Row:
    payload = {
        "wallet": wallet.lower(),
        "active": True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }
    return _insert(db.table("insurer_profiles"), payload)


def update_insurer_profile(db: Client, wallet: str, **kwargs) -> Row:
    existing = get_insurer_profile(db, wallet)
    if not existing:
        existing = create_insurer_profile(db, wallet)
    payload: Dict[str, Any] = {"updated_at": datetime.utcnow()}
    for key, value in kwargs.items():
        if value is None:
            continue
        payload[key] = value
    return _update(db.table("insurer_profiles"), {"wallet": wallet.lower()}, payload)


def get_active_lenders(db: Client) -> List[Row]:
    return _select_many(db.table("lender_profiles"), {"active": True})


def get_active_insurers(db: Client) -> List[Row]:
    return _select_many(db.table("insurer_profiles"), {"active": True})


# --- Liquidity ---


def get_liquidity_position(db: Client, wallet: str, role: str) -> Optional[Row]:
    return _select_one(
        db.table("liquidity_positions"),
        {"provider_wallet": wallet.lower(), "role": role}
    )


def upsert_liquidity_position(
    db: Client,
    wallet: str,
    role: str,
    amount_available: float,
    amount_locked: float = 0.0,
    chain_id: int = 1,
    asset: str = "ETH",
    last_sync_block: int = 0
) -> Row:
    payload = {
        "provider_wallet": wallet.lower(),
        "role": role,
        "chain_id": chain_id,
        "asset": asset,
        "amount_available": float(amount_available),
        "amount_locked": float(amount_locked),
        "last_sync_block": int(last_sync_block),
        "updated_at": datetime.utcnow(),
    }
    return _upsert(db.table("liquidity_positions"), payload, on_conflict="provider_wallet,role,chain_id,asset")


def create_or_update_liquidity(
    db: Client,
    wallet: str,
    role: str,
    amount_available: float,
    amount_locked: float,
    chain_id: int = 1,
    asset: str = "ETH",
    last_synced_block: Optional[int] = None,
) -> Row:
    payload = {
        "provider_wallet": wallet.lower(),
        "role": role,
        "chain_id": chain_id,
        "asset": asset,
        "amount_available": float(amount_available),
        "amount_locked": float(amount_locked),
        "updated_at": datetime.utcnow(),
    }
    if last_synced_block is not None:
        payload["last_sync_block"] = int(last_synced_block)
    return _upsert(db.table("liquidity_positions"), payload, on_conflict="provider_wallet,role,chain_id,asset")


# --- Loans ---


def create_loan_intent(
    db: Client,
    borrower_wallet: str,
    offer_id: str,
    amount: float,
    duration_days: int,
    chosen_lender_wallet: str,
    apr_bps: int,
    expires_at: datetime,
    chosen_insurer_wallet: Optional[str] = None,
    premium_bps: Optional[int] = None
) -> Row:
    payload = {
        "borrower_wallet": borrower_wallet.lower(),
        "offer_id": offer_id,
        "amount": float(amount),
        "duration_days": int(duration_days),
        "chosen_lender_wallet": chosen_lender_wallet.lower(),
        "chosen_insurer_wallet": chosen_insurer_wallet.lower() if chosen_insurer_wallet else None,
        "apr_bps": int(apr_bps),
        "premium_bps": int(premium_bps) if premium_bps is not None else None,
        "status": "created",
        "expires_at": expires_at,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }
    return _insert(db.table("loan_intents"), payload)


def create_loan(db: Client, data: Dict[str, Any]) -> Row:
    payload = dict(data)
    payload["created_at"] = payload.get("created_at") or datetime.utcnow()
    payload["updated_at"] = payload.get("updated_at") or datetime.utcnow()
    return _insert(db.table("loans"), payload)


def get_loan(db: Client, loan_id: str) -> Optional[Row]:
    return _select_one(db.table("loans"), {"loan_id": loan_id})


def get_loans_by_wallet(db: Client, wallet: str, status: Optional[str] = None) -> List[Row]:
    filters = {"borrower_wallet": wallet.lower()}
    if status:
        filters["status"] = status
    return _select_many(db.table("loans"), filters, order_by="created_at", desc=True)


def get_lender_loans(db: Client, wallet: str, status: Optional[str] = None) -> List[Row]:
    filters = {"lender_wallet": wallet.lower()}
    if status:
        filters["status"] = status
    return _select_many(db.table("loans"), filters, order_by="created_at", desc=True)


def get_insurer_loans(db: Client, wallet: str, status: Optional[str] = None) -> List[Row]:
    filters = {"insurer_wallet": wallet.lower()}
    if status:
        filters["status"] = status
    return _select_many(db.table("loans"), filters, order_by="created_at", desc=True)


def update_loan_status(db: Client, loan_id: str, status_value: str, tx_hash: Optional[str] = None) -> Optional[Row]:
    payload: Dict[str, Any] = {"status": status_value, "updated_at": datetime.utcnow()}
    if status_value == "repaid":
        payload["tx_repay_hash"] = tx_hash
    elif status_value == "defaulted":
        payload["tx_default_hash"] = tx_hash
    return _update(db.table("loans"), {"loan_id": loan_id}, payload)


def update_loan_fields(db: Client, loan_id: str, payload: Dict[str, Any]) -> Optional[Row]:
    payload = dict(payload)
    payload["updated_at"] = datetime.utcnow()
    return _update(db.table("loans"), {"loan_id": loan_id}, payload)


def get_overdue_loans(db: Client, now: datetime) -> List[Row]:
    query = db.table("loans").select("*")
    query = query.eq("status", "active")
    query = query.filter("grace_end_ts", "not.is", "null")
    query = query.lt("grace_end_ts", now.isoformat())
    result = query.execute()
    return _rows(result.data)


# --- Risk and defaults ---


def has_active_cooldown(db: Client, wallet: str) -> bool:
    now = datetime.utcnow().isoformat()
    query = db.table("risk_actions").select("id")
    query = query.eq("wallet", wallet.lower()).eq("action", "cooldown")
    query = query.or_(f"ends_at.is.null,ends_at.gt.{now}")
    result = query.execute()
    return bool(result.data)


def create_risk_action(
    db: Client,
    wallet: str,
    action: str,
    reason: str,
    starts_at: datetime,
    ends_at: Optional[datetime] = None
) -> Row:
    payload = {
        "wallet": wallet.lower(),
        "action": action,
        "reason": reason,
        "starts_at": starts_at,
        "ends_at": ends_at,
        "created_at": datetime.utcnow(),
    }
    return _insert(db.table("risk_actions"), payload)


def get_active_risk_actions(db: Client, wallet: str) -> List[Row]:
    now = datetime.utcnow().isoformat()
    query = db.table("risk_actions").select("*")
    query = query.eq("wallet", wallet.lower())
    query = query.or_(f"ends_at.is.null,ends_at.gt.{now}")
    result = query.execute()
    return _rows(result.data)


def end_risk_action(db: Client, action_id: str, ends_at: datetime) -> Optional[Row]:
    return _update(db.table("risk_actions"), {"id": action_id}, {"ends_at": ends_at})


def get_defaults_by_wallet(db: Client, wallet: str) -> List[Row]:
    return _select_many(
        db.table("defaults_registry"),
        {"wallet": wallet.lower()},
        order_by="default_ts",
        desc=True
    )


def get_recent_defaults(db: Client, limit: int = 50) -> List[Row]:
    return _select_many(
        db.table("defaults_registry"),
        {},
        order_by="default_ts",
        desc=True,
        limit=limit,
    )


def get_default_by_loan(db: Client, loan_id: str) -> Optional[Row]:
    return _select_one(db.table("defaults_registry"), {"loan_id": loan_id})


def get_default_stats(db: Client) -> Dict[str, Any]:
    result = db.table("defaults_registry").select("principal,resolved").execute()
    rows = result.data or []
    total_defaults = len(rows)
    total_principal = sum(float(r.get("principal") or 0.0) for r in rows)
    unresolved = len([r for r in rows if not r.get("resolved")])
    return {
        "total_defaults": total_defaults,
        "total_principal_defaulted": float(total_principal),
        "average_default_amount": float(total_principal / total_defaults) if total_defaults > 0 else 0.0,
        "unresolved_defaults": unresolved,
    }


def get_default_events(db: Client, limit: int = 50) -> List[Row]:
    query = db.table("loan_events").select("*")
    query = query.eq("type", "defaulted").order("event_ts", desc=True).limit(limit)
    result = query.execute()
    return _rows(result.data)


# --- Loan events ---


def create_loan_event(db: Client, data: dict) -> Row:
    payload = dict(data)
    payload.setdefault("event_ts", datetime.utcnow())
    payload.setdefault("created_at", datetime.utcnow())
    return _insert(db.table("loan_events"), payload)


def create_default_registry_entry(db: Client, data: dict) -> Row:
    payload = {
        "wallet": (data.get("wallet") or "").lower(),
        "loan_id": data.get("loan_id"),
        "chain_id": data.get("chain_id", config.CHAIN_ID),
        "principal": float(data.get("principal") or 0.0),
        "default_ts": data.get("default_ts") or datetime.utcnow(),
        "tx_hash": data.get("tx_hash"),
        "resolved": bool(data.get("resolved") or False),
        "resolution_ts": data.get("resolution_ts"),
        "created_at": datetime.utcnow(),
    }
    return _insert(db.table("defaults_registry"), payload)


def get_verifications_by_wallet(db: Client, wallet: str) -> List[Row]:
    return get_verifications(db, wallet)

# --- Lender loan options (simple off-chain offers) ---

def get_lender_option(db: Client, option_id: int) -> Optional[Row]:
    return _select_one(db.table("lender_loan_options"), {"id": int(option_id)})

def get_lender_options(db: Client, lender_id: int, active_only: bool = True) -> List[Row]:
    filters: Dict[str, Any] = {"lender_id": int(lender_id)}
    if active_only:
        filters["active"] = True
    return _select_many(db.table("lender_loan_options"), filters, order_by="duration_days", desc=False)


from typing import Optional, List
from supabase import Client

def get_matching_lender_options(db: Client, amount: float, borrower_score: Optional[int]) -> List[dict]:
    query = db.table("lender_loan_options").select("*")
    query = query.eq("active", True)
    query = query.lte("min_amount", float(amount))
    query = query.gte("amount_available", float(amount))

    # Apply min_score filter directly from lender_loan_options
    if borrower_score is not None:
        query = query.or_(f"min_score.is.null,min_score.lte.{int(borrower_score)}")

    res = query.execute()
    return res.data or []



def decrement_lender_option_liquidity(db: Client, option_id: int, amount: float) -> Optional[Row]:
    option = get_lender_option(db, option_id)
    if not option:
        return None
    remaining = float(option.amount_available or 0.0) - float(amount)
    payload: Dict[str, Any] = {
        "amount_available": max(0.0, remaining),
        "updated_at": datetime.utcnow(),
    }
    if remaining <= 0:
        payload["active"] = False
    return _update(db.table("lender_loan_options"), {"id": int(option_id)}, payload)

def get_loans_by_borrower_id(db: Client, borrower_id: int) -> List[Row]:
    return _select_many(
        db.table("loans"),
        {"borrower_id": int(borrower_id)},
        order_by="created_at",
        desc=True,
    )

def get_borrower_loan(db: Client, loan_id: str, borrower_id: int) -> Optional[Row]:
    loan = get_loan(db, loan_id)
    if not loan:
        return None
    if loan.borrower_id is not None and int(loan.borrower_id) != int(borrower_id):
        return None
    return loan

def _rows(data):
    if not data:
        return []
    return [Row(**r) if not isinstance(r, Row) else r for r in data]
