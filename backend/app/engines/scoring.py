from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Tuple

from ..database import get_db, get_setting, rows_to_dicts, safe_json_loads
from ..schemas import DEFAULT_PAYMENT_RED_FLAGS

DEFAULT_OTHER_RULES = [
    # Domain & Infrastructure
    {"id": "DI-01", "rule_group": "domain_infra", "name": "Domain recently registered (< 90 days)", "description": "Newly created domains pose higher phishing/scam risk.", "weight": 12, "keywords": []},
    {"id": "DI-02", "rule_group": "domain_infra", "name": "Domain registration unavailable / privacy-protected", "description": "Registrant details redacted or unavailable.", "weight": 6, "keywords": []},
    {"id": "DI-03", "rule_group": "domain_infra", "name": "Look-alike / typosquatting / homoglyph domain", "description": "Domain mimics a protected brand or uses homoglyphs.", "weight": 15, "keywords": []},
    {"id": "DI-04", "rule_group": "domain_infra", "name": "Authorised blacklist / threat-intel match", "description": "Domain appears in an authorised blacklist or threat feed.", "weight": 20, "keywords": []},
    {"id": "DI-05", "rule_group": "domain_infra", "name": "Suspicious / short-lived SSL certificate", "description": "Self-signed, expired, or newly issued free DV cert on financial claim.", "weight": 8, "keywords": []},
    {"id": "DI-06", "rule_group": "domain_infra", "name": "Hosting / IP shared with multiple suspicious domains", "description": "Multiple reported domains resolve to the same IP or nameserver.", "weight": 11, "keywords": []},
    {"id": "DI-07", "rule_group": "domain_infra", "name": "High-risk / disposable TLD", "description": "Uses TLD frequently abused in phishing campaigns (.xyz/.top/.shop/.vip/.loan/.bet).", "weight": 7, "keywords": [".xyz", ".top", ".shop", ".vip", ".loan", ".bet", ".click", ".buzz"]},
    # Website Content
    {"id": "WC-01", "rule_group": "website_content", "name": "Unrealistic offers or guaranteed returns", "description": "Promises guaranteed/doubled profits or unrealistic daily income.", "weight": 12, "keywords": ["guaranteed return", "double your money", "daily profit", "100% return", "risk free", "earn 5000"]},
    {"id": "WC-02", "rule_group": "website_content", "name": "Fake government / financial / institutional identity", "description": "Impersonates bank, regulator, courier, or government agency.", "weight": 14, "keywords": ["rbi", "sbi", "hdfc", "income tax", "epfo", "cyber police", "parivahan", "india post", "sebi"]},
    {"id": "WC-03", "rule_group": "website_content", "name": "Urgent payment / threat / account-block demand", "description": "Coerces victim via urgency or suspension threat.", "weight": 11, "keywords": ["urgent", "suspended", "blocked today", "within 24 hours", "immediate", "last chance", "penalty", "digital arrest"]},
    {"id": "WC-04", "rule_group": "website_content", "name": "Requests for sensitive credentials / OTP / KYC", "description": "Contains forms asking for OTP, PIN, PAN, Aadhaar, or bank password.", "weight": 13, "keywords": ["otp", "cvv", "mpin", "pan card", "aadhaar", "password", "kyc update", "netbanking"]},
    {"id": "WC-05", "rule_group": "website_content", "name": "Fake customer-support / contact information", "description": "Unverified mobile helpline or Gmail/Telegram used for official brand support.", "weight": 9, "keywords": ["customer care", "helpline", "toll free", "@gmail.com", "whatsapp support"]},
    {"id": "WC-06", "rule_group": "website_content", "name": "Suspicious redirects / shortener chain", "description": "Multiple HTTP/JS hops or redirect to unrelated domain.", "weight": 10, "keywords": []},
    {"id": "WC-07", "rule_group": "website_content", "name": "APK / remote-access download prompt", "description": "Encourages sideloading APK or remote screen-sharing app.", "weight": 14, "keywords": [".apk", "anydesk", "teamviewer", "download app", "quicksupport"]},
    # Intelligence Correlation
    {"id": "IC-01", "rule_group": "correlation", "name": "Multiple NCRP complaints referencing domain", "description": "Appears across 2+ independent NCRP complaints.", "weight": 15, "keywords": []},
    {"id": "IC-02", "rule_group": "correlation", "name": "Associated with previously blacklisted/actioned domain", "description": "Linked via IP, NS, redirect, or shared contact to a blacklisted site.", "weight": 16, "keywords": []},
    {"id": "IC-03", "rule_group": "correlation", "name": "Repeated payment identifier across complaints", "description": "Same UPI/VPA/Crypto wallet appears in multiple complaints.", "weight": 14, "keywords": []},
    {"id": "IC-04", "rule_group": "correlation", "name": "Visual/template similarity to known fraud site", "description": "Perceptual screenshot hash or content matches prior fraud site.", "weight": 10, "keywords": []},
]


def load_active_rules() -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = rows_to_dicts(conn.execute("SELECT * FROM rules ORDER BY rule_group, id").fetchall())
        for r in rows:
            r["keywords"] = safe_json_loads(r.pop("keywords_json", "[]"), [])
            r["enabled"] = bool(r["enabled"])
            r["is_builtin"] = bool(r["is_builtin"])
        return rows


def get_rule_version_hash() -> str:
    rules = load_active_rules()
    thresholds = get_thresholds()
    payload = json.dumps({"rules": rules, "thresholds": thresholds}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def get_thresholds() -> Dict[str, int]:
    raw = get_setting("risk_thresholds", '{"low_max":25,"medium_max":50,"high_max":75}')
    return safe_json_loads(raw, {"low_max": 25, "medium_max": 50, "high_max": 75})


def classify_risk_level(pct: float, thresholds: Dict[str, int] | None = None) -> str:
    t = thresholds or get_thresholds()
    if pct <= t.get("low_max", 25):
        return "Low"
    if pct <= t.get("medium_max", 50):
        return "Medium"
    if pct <= t.get("high_max", 75):
        return "High"
    return "Critical"


def seed_default_rules(now_iso: str) -> None:
    with get_db() as conn:
        existing = conn.execute("SELECT COUNT(*) as c FROM rules").fetchone()["c"]
        if existing > 0:
            return
        for rf in DEFAULT_PAYMENT_RED_FLAGS:
            conn.execute(
                """
                INSERT INTO rules (id, rule_group, name, description, weight, keywords_json, enabled, is_builtin, updated_at)
                VALUES (?, 'payment', ?, ?, ?, ?, ?, 1, ?)
                """,
                (rf["id"], rf["name"], rf["name"], rf["weight"], json.dumps(rf["keywords"]), 1 if rf["enabled"] else 0, now_iso),
            )
        for r in DEFAULT_OTHER_RULES:
            conn.execute(
                """
                INSERT INTO rules (id, rule_group, name, description, weight, keywords_json, enabled, is_builtin, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?)
                """,
                (r["id"], r["rule_group"], r["name"], r["description"], r["weight"], json.dumps(r["keywords"]), now_iso),
            )


def evaluate_payment_risk(
    *,
    domain: str,
    visible_text: str,
    complaint_text: str,
    payment_modes: List[str],
    payment_details: Dict[str, Any],
    upi_ids: List[str],
    rules: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    all_rules = [r for r in (rules or load_active_rules()) if r["rule_group"] == "payment" and r["enabled"]]
    combined = f"{visible_text} {complaint_text}".lower()
    triggered: List[Dict[str, Any]] = []
    applicable_weight = 0
    triggered_weight = 0
    applicable_count = 0

    for rule in all_rules:
        applicable_count += 1
        w = int(rule["weight"])
        applicable_weight += w
        rid = rule["id"]
        hit = False
        reason = ""

        if rid == "PRF-04" and payment_details.get("vpa_brand_mismatch"):
            hit = True
            reason = f"UPI VPA(s) {', '.join(upi_ids[:2]) or 'reported'} do not match claimed brand/domain '{domain}'."
        elif rid == "PRF-05" and len(upi_ids) >= 2:
            hit = True
            reason = f"{len(upi_ids)} distinct UPI IDs observed across site/complaints: {', '.join(upi_ids[:3])}."
        elif rid == "PRF-09" and payment_details.get("gateway_mismatch"):
            hit = True
            reason = f"Payment gateway domain '{payment_details.get('gateway_domain')}' does not match '{domain}'."
        elif rid == "PRF-10" and payment_details.get("cross_domain_checkout"):
            hit = True
            reason = f"Checkout redirects to external domain '{payment_details.get('gateway_domain')}'."
        elif rid == "PRF-13" and payment_details.get("qr_unidentified"):
            hit = True
            reason = "QR code payload lacks verified commercial merchant beneficiary name."
        elif rid == "PRF-14" and payment_details.get("mode_inconsistent"):
            hit = True
            reason = "Payment method (e.g., personal UPI / crypto / gift card) is inconsistent with claimed business."
        elif rid == "PRF-15" and payment_details.get("rotated_upi"):
            hit = True
            reason = "Multiple changed payment identifiers recorded over time."
        else:
            kws = [k.lower() for k in rule.get("keywords", []) if not k.endswith("_vpa") and "_" not in k]
            matched_kws = [k for k in kws if k in combined]
            if matched_kws:
                hit = True
                reason = f"Detected payment indicator(s): {', '.join(matched_kws[:4])}."

        if hit:
            triggered_weight += w
            triggered.append({"id": rid, "name": rule["name"], "weight": w, "reason": reason})

    # Normalize gently against a realistic active ceiling (top 60% of total weight = 100%)
    denom = max(1, int(applicable_weight * 0.55))
    pct = round(min(100.0, (triggered_weight / denom) * 100.0), 1)
    thresholds = get_thresholds()

    anonymous = any(m in payment_modes for m in ("Cryptocurrency/virtual digital assets", "Gift cards/vouchers")) or any(
        f["id"] in ("PRF-01", "PRF-11", "PRF-12") for f in triggered
    )
    unauth_gw = "Yes" if any(f["id"] == "PRF-08" for f in triggered) else ("Requires Verification" if any(f["id"] in ("PRF-07", "PRF-09") for f in triggered) else "No")

    return {
        "payment_modes": payment_modes,
        "payment_gateway_status": "Identified" if payment_details.get("gateway_name") else "Not Identified",
        "payment_gateway_name": payment_details.get("gateway_name", ""),
        "gateway_domain": payment_details.get("gateway_domain", ""),
        "beneficiary_info": "Visible" if payment_details.get("beneficiary_visible") else "Not Visible",
        "anonymous_payment_indicator": "Yes" if anonymous else "No",
        "suspicious_payment_indicator": "Yes" if (len(triggered) >= 1 or pct >= 25) else "No",
        "illegal_gateway_indicator": unauth_gw,
        "num_red_flags": len(triggered),
        "num_applicable_criteria": applicable_count,
        "weighted_score": triggered_weight,
        "payment_risk_percentage": pct,
        "risk_level": classify_risk_level(pct, thresholds),
        "triggered_flags": triggered,
    }


def evaluate_website_risk(
    *,
    domain: str,
    domain_intel: Dict[str, Any],
    blacklist_status: str,
    lookalike: Dict[str, Any],
    redirect_chain: List[Dict[str, Any]],
    visible_text: str,
    complaint_text: str,
    payment_risk: Dict[str, Any],
    complaint_count: int,
    shared_infra_count: int,
    repeated_upi_count: int,
    visual_clone_match: bool,
    enrichment_mode: str,
    rules: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    """Computes transparent 4-group Website Risk Profile with dynamic applicable-criteria denominator for offline honesty."""
    all_rules = [r for r in (rules or load_active_rules()) if r["enabled"]]
    combined = f"{visible_text} {complaint_text} {domain}".lower()

    triggered: List[Dict[str, Any]] = []
    skipped_offline: List[str] = []
    applicable_count = 0
    applicable_weight = 0
    triggered_weight = 0

    group_breakdown: Dict[str, Dict[str, int]] = {
        "domain_infra": {"triggered": 0, "applicable": 0, "weight": 0},
        "website_content": {"triggered": 0, "applicable": 0, "weight": 0},
        "payment": {"triggered": 0, "applicable": 0, "weight": 0},
        "correlation": {"triggered": 0, "applicable": 0, "weight": 0},
    }

    offline_only_intel = enrichment_mode == "LOCAL_ONLY" and domain_intel.get("availability") == "EXTERNAL_UNAVAILABLE"

    # Carry over payment flags cleanly
    pay_flag_ids = {f["id"]: f for f in payment_risk.get("triggered_flags", [])}

    for rule in all_rules:
        rid = rule["id"]
        grp = rule["rule_group"]
        w = int(rule["weight"])
        if grp not in group_breakdown:
            group_breakdown[grp] = {"triggered": 0, "applicable": 0, "weight": 0}

        # Dynamic applicable-criteria exclusion when offline external telemetry is unavailable
        if offline_only_intel and rid in ("DI-01", "DI-02", "DI-05"):
            skipped_offline.append(f"{rid}: {rule['name']} (excluded — external WHOIS/TLS unavailable offline)")
            continue

        applicable_count += 1
        applicable_weight += w
        group_breakdown[grp]["applicable"] += 1

        hit = False
        reason = ""

        if grp == "payment":
            if rid in pay_flag_ids:
                hit = True
                reason = pay_flag_ids[rid]["reason"]
        elif rid == "DI-01":
            age = domain_intel.get("domain_age_days")
            if isinstance(age, (int, float)) and age < 90:
                hit = True
                reason = f"Domain registered only {int(age)} days ago."
        elif rid == "DI-02":
            if domain_intel.get("privacy_protected"):
                hit = True
                reason = "WHOIS/RDAP registrant identity is privacy-redacted."
        elif rid == "DI-03":
            if lookalike.get("is_lookalike"):
                hit = True
                reason = f"{lookalike.get('reason')} (vs. official '{lookalike.get('official')}')."
        elif rid == "DI-04":
            if blacklist_status == "Confirmed Blacklisted":
                hit = True
                reason = "Domain matched an authorised blacklist source."
        elif rid == "DI-05":
            ssl_note = str(domain_intel.get("ssl_note", "")).lower()
            if any(x in ssl_note for x in ("self-signed", "short-lived", "expired", "mismatch", "missing")):
                hit = True
                reason = f"Certificate warning: {domain_intel.get('ssl_note')}."
        elif rid == "DI-06":
            if shared_infra_count >= 2:
                hit = True
                reason = f"Shares hosting IP / nameservers with {shared_infra_count} reported domains."
        elif rid == "WC-06":
            if len(redirect_chain) >= 2:
                hit = True
                reason = f"Multi-hop redirect chain detected ({len(redirect_chain)} hops)."
        elif rid == "IC-01":
            if complaint_count >= 2:
                hit = True
                reason = f"Referenced in {complaint_count} separate NCRP complaints."
        elif rid == "IC-02":
            if blacklist_status in ("Confirmed Blacklisted", "Reported") or shared_infra_count >= 2:
                hit = True
                reason = f"Linked to reported/blacklisted infrastructure ({blacklist_status}, {shared_infra_count} shared-infra peers)."
        elif rid == "IC-03":
            if repeated_upi_count >= 2:
                hit = True
                reason = f"Payment identifier reused across {repeated_upi_count} complaints."
        elif rid == "IC-04":
            if visual_clone_match:
                hit = True
                reason = "Perceptual screenshot hash resembles another reported fraud site."
        else:
            kws = [k.lower() for k in rule.get("keywords", [])]
            matched = [k for k in kws if k in combined]
            if matched:
                hit = True
                reason = f"Matched rule keywords: {', '.join(matched[:4])}."

        if hit:
            triggered_weight += w
            group_breakdown[grp]["triggered"] += 1
            group_breakdown[grp]["weight"] += w
            triggered.append({
                "id": rid,
                "group": grp,
                "name": rule["name"],
                "weight": w,
                "reason": reason,
            })

    denom = max(1, int(applicable_weight * 0.42))
    pct = round(min(100.0, (triggered_weight / denom) * 100.0), 1)
    thresholds = get_thresholds()

    return {
        "num_red_flags": len(triggered),
        "num_applicable_criteria": applicable_count,
        "skipped_offline_criteria": skipped_offline,
        "weighted_risk_score": triggered_weight,
        "red_flag_percentage": pct,
        "risk_level": classify_risk_level(pct, thresholds),
        "group_breakdown": group_breakdown,
        "triggered_flags": triggered,
        "rule_version_hash": get_rule_version_hash(),
        "thresholds_used": thresholds,
    }
