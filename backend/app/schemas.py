from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

# ── Exact Taxonomies from Official Hackathon Requirement Document ─────────

DOMAIN_STATUSES = [
    "New",
    "Previously Reported",
    "Blacklisted",
    "Under Monitoring",
    "Previously Actioned",
    "Whitelisted or Benign",
]

FAILED_ACCESS_REASONS = [
    "Page unavailable",
    "Login required",
    "Private profile",
    "Account suspended",
    "Access denied",
    "CAPTCHA/bot protection",
    "Geo-blocked",
    "Timeout",
    "Domain expired",
    "DNS resolution failure",
]

BLACKLIST_STATUSES = [
    "Confirmed Blacklisted",
    "Reported",
    "Suspected",
    "Not Found",
    "Unknown",
]

PAYMENT_MODES = [
    "UPI",
    "UPI QR",
    "Bank account transfer",
    "IMPS/NEFT/RTGS",
    "Debit/Credit Card",
    "Net Banking",
    "Payment gateway",
    "Wallets",
    "Cryptocurrency/virtual digital assets",
    "Gift cards/vouchers",
    "Payment links",
    "QR-code based payments",
    "International payment methods",
    "Other payment mechanisms",
]

DEFAULT_PAYMENT_RED_FLAGS = [
    {"id": "PRF-01", "name": "Anonymous fund transfer mechanisms", "weight": 12, "enabled": True, "keywords": ["anonymous", "untraceable", "crypto only", "usdt", "gift card"]},
    {"id": "PRF-02", "name": "Personal/individual bank account for commercial claim", "weight": 10, "enabled": True, "keywords": ["savings account", "personal account", "current name", "transfer to personal"]},
    {"id": "PRF-03", "name": "Payment to unrelated third-party accounts", "weight": 10, "enabled": True, "keywords": ["third party", "agent account", "relative account", "friend account"]},
    {"id": "PRF-04", "name": "UPI ID inconsistent with claimed business/entity", "weight": 12, "enabled": True, "keywords": ["mismatch_vpa"]},
    {"id": "PRF-05", "name": "Multiple unrelated UPI IDs/accounts", "weight": 9, "enabled": True, "keywords": ["multiple_upi"]},
    {"id": "PRF-06", "name": "Payment links redirecting to unknown/suspicious domains", "weight": 11, "enabled": True, "keywords": ["pay.xyz", "shorturl", "bit.ly", "tinyurl", "paylink"]},
    {"id": "PRF-07", "name": "Suspicious or unidentified payment gateways", "weight": 10, "enabled": True, "keywords": ["fastpay", "quickpay-desk", "unverified-pg", "instantsettle"]},
    {"id": "PRF-08", "name": "Illegal or unauthorised payment gateway integration", "weight": 14, "enabled": True, "keywords": ["unauthorised gateway", "no kyc gateway", "bypass pg"]},
    {"id": "PRF-09", "name": "Payment gateway/domain mismatch", "weight": 9, "enabled": True, "keywords": ["gateway_mismatch"]},
    {"id": "PRF-10", "name": "Payment pages hosted on a different suspicious domain", "weight": 10, "enabled": True, "keywords": ["cross_domain_pay"]},
    {"id": "PRF-11", "name": "Cryptocurrency-only or difficult-to-trace payment requests", "weight": 13, "enabled": True, "keywords": ["usdt", "btc", "trc20", "erc20", "binance", "crypto wallet"]},
    {"id": "PRF-12", "name": "Requests for payment through gift cards/vouchers", "weight": 11, "enabled": True, "keywords": ["gift card", "voucher", "redeem code", "amazon pay code", "google play code"]},
    {"id": "PRF-13", "name": "QR codes with unidentified beneficiary information", "weight": 10, "enabled": True, "keywords": ["qr_unidentified"]},
    {"id": "PRF-14", "name": "Payment methods inconsistent with claimed nature of business", "weight": 8, "enabled": True, "keywords": ["inconsistent_mode"]},
    {"id": "PRF-15", "name": "Repeated changes in payment identifiers", "weight": 9, "enabled": True, "keywords": ["rotated_upi"]},
    {"id": "PRF-16", "name": "Payment details embedded in images/text rather than recognised interface", "weight": 8, "enabled": True, "keywords": ["screenshot qr", "send screenshot", "whatsapp qr", "pay on image"]},
]

WEBSITE_TYPES = [
    "Phishing website",
    "Fake website",
    "Impersonation website",
    "Fake government website",
    "Fake banking/financial website",
    "Fake investment/trading website",
    "Fake loan website",
    "Fake job/recruitment website",
    "Fake e-commerce/shopping website",
    "Fake customer-care/support website",
    "Fake service-provider website",
    "Fake social-media/login page",
    "Malware/malicious download website",
    "Scam/fraud landing page",
    "Gambling/betting-related website",
    "Illegal content website",
    "Fraudulent payment website",
    "Cryptocurrency/virtual-asset scam website",
    "Other cyber-fraud website",
    "Suspicious website – category undetermined",
    "Benign/legitimate website",
]

MONITORING_CHANGE_TYPES = [
    "IP changes",
    "DNS changes",
    "Hosting changes",
    "Registrar changes",
    "SSL certificate changes",
    "Website content changes",
    "Payment gateway changes",
    "Payment identifier changes",
    "Newly identified related domains",
    "Blacklist status changes",
    "Website availability/status changes",
]

RELATIONSHIP_TYPES = [
    "SAME_PUBLIC_IDENTIFIER",
    "SHARED_INFRASTRUCTURE",
    "PUBLICLY_DOCUMENTED_INTERACTION",
    "SIMILARITY_BASED_ASSOCIATION",
    "UNVERIFIED_RELATIONSHIP",
]

ACCESS_BASIS_TYPES = [
    "NCRP_COMPLAINT",
    "PUBLIC_WEB",
    "APPROVED_API",
    "AUTHORISED_FEED",
    "VICTIM_SUBMITTED",
    "AUTHORISED_DISCLOSURE",
    "EXTERNAL_UNAVAILABLE",
]

ROLES = [
    "Analyst",
    "Senior Investigator",
    "Approving Officer",
    "Auditor",
]

# ── API Request Models ─────────────────────────────────────────────────────

class VerificationRequest(BaseModel):
    verification_status: str = Field(..., description="Confirmed | Rejected | Requires Further Examination | Benign/False Positive | Modified")
    verified_website_type: Optional[str] = None
    verified_fraud_type: Optional[str] = None
    reviewer_remarks: Optional[str] = ""
    confirmed_red_flags: Optional[List[str]] = None
    action_recommended: Optional[str] = None

class RelationshipVerifyRequest(BaseModel):
    verification_status: str
    officer_remarks: Optional[str] = ""
    attribution_asserted: bool = False
    supporting_evidence_id: Optional[str] = None

class NoticeCreateRequest(BaseModel):
    website_id: str
    intermediary_type: str = Field(..., description="Domain Registrar | Hosting Provider | Social Media Platform | Payment Service Provider")
    intermediary_name: str
    intermediary_email: Optional[str] = "nodal-officer@intermediary.example"
    officer_name: Optional[str] = "Inspector Cyber Crime Wing"
    officer_designation: Optional[str] = "Authorised Cyber Patrolling Officer"
    reference_number: Optional[str] = None
    custom_notes: Optional[str] = ""

class NoticeApprovalRequest(BaseModel):
    status: str  # Recommended | Approved | Rejected
    remarks: Optional[str] = ""

class RuleCreateRequest(BaseModel):
    rule_group: str  # domain_infra | website_content | payment | correlation
    name: str
    description: str
    weight: int = Field(ge=1, le=50)
    keywords: List[str] = []
    enabled: bool = True

class RuleUpdateRequest(BaseModel):
    weight: Optional[int] = Field(default=None, ge=1, le=50)
    enabled: Optional[bool] = None
    keywords: Optional[List[str]] = None
    description: Optional[str] = None

class CategoryCreateRequest(BaseModel):
    name: str
    description: Optional[str] = ""
    template_clause: Optional[str] = ""

class BlacklistSourceRequest(BaseModel):
    name: str
    source_type: str = "Authorised Feed"
    reliability: str = "High"
    enabled: bool = True
    domains: List[str] = []

class ThresholdUpdateRequest(BaseModel):
    low_max: int = 25
    medium_max: int = 50
    high_max: int = 75

class MonitorRunRequest(BaseModel):
    website_id: Optional[str] = None
    simulate_drift: bool = False

class DisclosureImportRequest(BaseModel):
    access_basis: str = Field(..., description="VICTIM_SUBMITTED | AUTHORISED_DISCLOSURE")
    source_label: str
    related_complaint_id: Optional[str] = None
    notes: Optional[str] = ""
    indicators: List[Dict[str, Any]] = []
    raw_content: str = ""

class ModeToggleRequest(BaseModel):
    offline_mode: bool

class AgentRunRequest(BaseModel):
    complaint_id: Optional[str] = None
    run_all_pending: bool = False
