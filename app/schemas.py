from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


class TierEnum(int, Enum):
    TIER_1 = 1
    TIER_2 = 2
    TIER_3 = 3


class RiskStateEnum(str, Enum):
    HEALTHY = "healthy"
    RESTRICTED = "restricted"
    FROZEN = "frozen"


class LoanStatusEnum(str, Enum):
    ACTIVE = "active"
    REPAID = "repaid"
    DEFAULTED = "defaulted"


class VerificationStatusEnum(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    FAILED = "failed"
    EXPIRED = "expired"


# Auth Schemas
class NonceResponse(BaseModel):
    nonce: str
    expires_at: datetime


class VerifyRequest(BaseModel):
    wallet: str = Field(..., description="Wallet address (0x...)")
    message: str = Field(..., description="Signed message")
    signature: str = Field(..., description="Signature hex string")


class VerifyResponse(BaseModel):
    token: str
    wallet: str
    user_id: int


# Registration / Login
class RegisterRequest(BaseModel):
    username: str
    password: str
    wallet: str
    tier: TierEnum = TierEnum.TIER_1


class RegisterResponse(BaseModel):
    user_id: int
    wallet: str
    username: str
    tier: int


class LoginRequest(BaseModel):
    username: str
    password: str

class TierStatusResponse(BaseModel):
    username: str
    wallet: str
    tier: int
    tier2: Dict[str, Any]
    tier3: Dict[str, Any]



# User/Profile Schemas
class UserResponse(BaseModel):
    id: int
    primary_wallet: str
    created_at: datetime


class WalletResponse(BaseModel):
    wallet: str
    user_id: int
    chain_id: int
    first_seen_ts: datetime
    last_seen_ts: datetime


# Verification Schemas
class VerificationStartRequest(BaseModel):
    provider: str = Field(..., description="gitcoin, worldcoin, etc.")
    wallet: str


class VerificationStartResponse(BaseModel):
    redirect_url: str
    verification_id: str


class VerificationStatusResponse(BaseModel):
    provider: str
    status: str
    score: Optional[float]
    verified_at: Optional[datetime]
    expires_at: Optional[datetime]


# Credit Profile Schemas
class CreditProfileResponse(BaseModel):
    wallet: str
    tier: int
    credit_score: int
    risk_points: int
    risk_state: str
    max_loan_amount: float
    max_duration_days: int
    grace_days: int
    explanations: List[str] = Field(default_factory=list)
    updated_at: datetime


class TierUpdateRequest(BaseModel):
    tier: TierEnum
    consent_flags: Dict[str, Any] = Field(default_factory=dict)
    additional_data: Optional[Dict[str, Any]] = None

# Tier verification (ENS / Passport)
class ENSVerifyRequest(BaseModel):
    ens_name: str = Field(..., description="ENS name to verify, e.g., vitalik.eth")

class ENSVerifyResponse(BaseModel):
    verified: bool
    ens_name: str
    resolved_address: Optional[str] = None

class PassportVerifyRequest(BaseModel):
    passport_number: str = Field(..., description="Client-provided passport identifier (optional/for record).")

class PassportVerifyResponse(BaseModel):
    verified: bool
    provider: str = "gitcoin"
    score: Optional[float] = None
    threshold: Optional[float] = None

# Lender Schemas
class LenderProfileRequest(BaseModel):
    active: Optional[bool] = None
    min_score: Optional[int] = None
    max_duration_days: Optional[int] = None
    max_amount_per_loan: Optional[float] = None
    insurance_required: Optional[bool] = None


class LenderProfileResponse(BaseModel):
    wallet: str
    min_score: int
    max_duration_days: int
    max_amount_per_loan: float
    insurance_required: bool
    active: bool
    created_at: datetime
    updated_at: datetime


class LiquidityResponse(BaseModel):
    wallet: str
    role: str
    chain_id: int
    asset: str
    amount_available: float
    amount_locked: float
    total: float


class DepositIntentRequest(BaseModel):
    amount: float


class WithdrawIntentRequest(BaseModel):
    amount: float


class IntentResponse(BaseModel):
    intent_id: str
    chain_id: int
    to: str
    data: str
    value: str
    expires_at: datetime


# Insurer Schemas
class InsurerProfileRequest(BaseModel):
    active: Optional[bool] = None
    min_score: Optional[int] = None
    premium_bps: Optional[int] = None
    max_coverage_amount: Optional[float] = None


class InsurerProfileResponse(BaseModel):
    wallet: str
    min_score: int
    premium_bps: int
    max_coverage_amount: float
    active: bool
    created_at: datetime
    updated_at: datetime


class InsurerExposureResponse(BaseModel):
    wallet: str
    total_exposure: float
    active_loans: int
    by_risk_bucket: Dict[str, float]


# Loan Schemas
class QuoteRequest(BaseModel):
    amount: float
    duration_days: int
    prefer_insured: bool = False


class Offer(BaseModel):
    offer_id: str
    lender_wallet: str
    apr_bps: int
    duration_days: int
    insured_available: bool
    insurer_wallet: Optional[str] = None
    premium_bps: Optional[int] = None
    grace_days: int
    required_collateral: Optional[float] = None
    estimated_total_payback: float


class QuoteResponse(BaseModel):
    offers: List[Offer]


class CreateIntentRequest(BaseModel):
    offer_id: str


class LoanResponse(BaseModel):
    loan_id: str
    chain_id: int
    borrower_wallet: str
    lender_wallet: str
    insurer_wallet: Optional[str]
    principal: float
    apr_bps: int
    premium_bps: Optional[int]
    collateral: Optional[float]
    start_ts: datetime
    due_ts: datetime
    grace_end_ts: Optional[datetime]
    status: str
    tx_create_hash: Optional[str]
    tx_repay_hash: Optional[str]
    tx_default_hash: Optional[str]
    created_at: datetime
    updated_at: datetime


class LoanListResponse(BaseModel):
    loans: List[LoanResponse]
    total: int


# Matching Engine Schemas
class MatchQuoteRequest(BaseModel):
    borrower_wallet: str
    score: int
    amount: float
    duration_days: int
    prefer_insured: bool = False


# Credit Engine Schemas
class CreditRecomputeRequest(BaseModel):
    wallet: str
    reason: str  # tier_change, loan_event, verification_update


class CreditRecomputeResponse(BaseModel):
    wallet: str
    credit_score: int
    risk_state: str
    max_loan_amount: float
    max_duration_days: int
    grace_days: int
    explanations: List[str]


# Config Schemas
class ConfigResponse(BaseModel):
    chain_id: int
    loan_contract_address: str
    liquidity_contract_address: str
    apr_min_bps: int
    apr_max_bps: int
    premium_min_bps: int
    premium_max_bps: int


# Health Check
class HealthResponse(BaseModel):
    status: str
    timestamp: datetime


# Tier Requirements Schemas
class TierRequirementsResponse(BaseModel):
    tier: int
    eligible: bool
    requirements: List[Dict[str, Any]]


class OnboardingStartRequest(BaseModel):
    display_handle: Optional[str] = None
    country_code: Optional[str] = None


class OnboardingStartResponse(BaseModel):
    wallet: str
    user_id: int
    tier: int
    message: str


# Terms Schema
class TermsResponse(BaseModel):
    min_apr_bps: int
    max_apr_bps: int
    grace_days: int
    max_amount: float
    max_duration_days: int
    insurer_eligible: bool


# Verification Submit Schema
class VerificationSubmitRequest(BaseModel):
    verification_id: str
    proof_hash: str
    score: Optional[float] = None


# Loan Intent Schema (for /loans/intent endpoint)
class LoanIntentRequest(BaseModel):
    offer_id: str


class LoanIntentResponse(BaseModel):
    intent_id: str
    chain_id: int
    to: str
    data: str
    value: str
    expires_at: datetime


# Lender Profile Request (updated)
class LenderProfileRequest(BaseModel):
    active: Optional[bool] = None
    min_tier: Optional[int] = None
    min_score: Optional[int] = None
    max_duration_days: Optional[int] = None
    max_amount_per_loan: Optional[float] = None
    base_apr_bps: Optional[int] = None
    insurance_required: Optional[bool] = None


class LenderProfileResponse(BaseModel):
    wallet: str
    min_tier: int
    min_score: Optional[int]
    max_duration_days: int
    max_amount_per_loan: float
    base_apr_bps: int
    insurance_required: bool
    active: bool
    created_at: datetime
    updated_at: datetime


# Insurer Profile Request (updated)
class InsurerProfileRequest(BaseModel):
    active: Optional[bool] = None
    min_tier: Optional[int] = None
    min_score: Optional[int] = None
    premium_bps: Optional[int] = None
    max_coverage_amount: Optional[float] = None


class InsurerProfileResponse(BaseModel):
    wallet: str
    min_tier: int
    min_score: Optional[int]
    premium_bps: int
    max_coverage_amount: float
    active: bool
    created_at: datetime
    updated_at: datetime

# ---------------- Borrower: simple off-chain loan selection -----------------

class BorrowerRequestLoanRequest(BaseModel):
    amount: float

class LenderOptionOut(BaseModel):
    option_id: int
    duration_days: int
    min_amount: float
    amount_available: float
    min_score: Optional[int] = None


class LenderMatchOut(BaseModel):
    lender_id: int
    lender_wallet: str
    min_score: Optional[int] = None
    options: List[LenderOptionOut]

class BorrowerRequestLoanResponse(BaseModel):
    borrower_id: int
    borrower_wallet: str
    credit_score: Optional[int]
    requested_amount: float
    lenders: List[LenderMatchOut]

class BorrowerSelectLoanRequest(BaseModel):
    loan_amt: float
    duration: int
    lender_id: int
    borrower_id: int
    option_id: int

class BorrowerSelectLoanResponse(BaseModel):
    loan_id: str
    status: str

class BorrowerLoanOut(BaseModel):
    loan_id: str
    borrower_id: Optional[int] = None
    lender_id: Optional[int] = None
    borrower_wallet: str
    lender_wallet: Optional[str] = None
    principal: float
    duration_days: int
    status: str
    created_at: datetime

class BorrowerLoanListResponse(BaseModel):
    loans: List[BorrowerLoanOut]
    total: int
