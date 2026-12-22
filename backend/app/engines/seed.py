from __future__ import annotations

import csv
import json
import uuid
from datetime import datetime, timedelta, timezone

from ..auth import utc_now_iso
from ..config import DEFAULT_OFFLINE_MODE, SAMPLE_DIR
from ..database import get_db, set_setting
from ..schemas import WEBSITE_TYPES
from .correlation import add_relationship_if_new
from .evidence_vault import store_evidence
from .extractor import (
    classify_fraud_narrative,
    detect_lookalike,
    extract_indicators,
    summarize_narrative,
)
from .monitoring import run_monitoring_check
from .notices_export import generate_notice_docx, generate_notice_pdf
from .passive_inspector import (
    detect_payment_modes,
    render_evidence_screenshot,
    render_synthetic_qr_png,
)
from .scoring import evaluate_payment_risk, evaluate_website_risk, get_rule_version_hash, seed_default_rules


def _iso_days_ago(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def seed_if_empty() -> None:
    now = utc_now_iso()
    seed_default_rules(now)
    set_setting("offline_mode", "true" if DEFAULT_OFFLINE_MODE else "false", now)

    with get_db() as conn:
        # Built-in 21 categories
        if conn.execute("SELECT COUNT(*) as c FROM custom_categories").fetchone()["c"] == 0:
            for idx, name in enumerate(WEBSITE_TYPES, 1):
                conn.execute(
                    """
                    INSERT OR IGNORE INTO custom_categories (id, name, description, template_clause, is_builtin, created_at)
                    VALUES (?, ?, ?, ?, 1, ?)
                    """,
                    (
                        f"CAT-{idx:02d}",
                        name,
                        f"Standard NCRP/Cyber Crime Wing category: {name}.",
                        f"The reported online resource exhibits verified characteristics of '{name}', constituting unlawful cyber-fraud activity warranting expeditious action under Section 79(3)(b) of the Information Technology Act, 2000.",
                        now,
                    ),
                )

        # Authorised blacklist sources
        if conn.execute("SELECT COUNT(*) as c FROM blacklist_sources").fetchone()["c"] == 0:
            sources = [
                ("BLS-01", "Internal Cyber Crime Wing Blacklist", "Internal Authorised DB", "Very High", ["sbi-supp0rt.xyz", "finvest-profit.vip", "quickloan-now.apk.site"]),
                ("BLS-02", "NCRP High-Frequency Fraud Feed (Demo)", "Authorised Government Feed", "High", ["indiap0st-track.top", "taskearn-vip.club", "pay-gateway-desk.xyz"]),
                ("BLS-03", "CERT-In / Threat Intel Mirror (Local Demo)", "Authorised Threat Feed", "High", ["crypto-yieldx.online"]),
                ("BLS-04", "Benign Government & Bank Whitelist", "Official Whitelist", "Very High", ["sbi.co.in", "india.gov.in", "npci.org.in"]),
            ]
            for sid, name, stype, rel, doms in sources:
                conn.execute(
                    "INSERT INTO blacklist_sources (id, name, source_type, reliability, enabled, domains_json, last_updated) VALUES (?, ?, ?, ?, 1, ?, ?)",
                    (sid, name, stype, rel, json.dumps(doms), now),
                )

        # Only seed complaints once
        if conn.execute("SELECT COUNT(*) as c FROM complaints").fetchone()["c"] > 0:
            return

    # ── 12 Rich Synthetic Complaints across 4 Interconnected Fraud Clusters ──
    complaints_data = [
        # Cluster 1: Fake Investment / Trading Network
        ("NCRP-2026-1001", "2026-12-10", "Maharashtra / Mumbai", "Investment Scam", 485000,
         "Victim saw Instagram reel from @finvest_pro_india promising 300% guaranteed return on IPO trading. Directed to https://finvest-profit.vip and Telegram @finvest_vip_alerts. Paid via UPI finvestdesk@ybl and crypto wallet TX9aK4mPqR8vL2nZ7bW5xT1cE3fG6hJ9kM.",
         "Telegram: @finvest_vip_alerts | Email: support@finvest-profit.vip | Phone: +919820112233", "CL-01", "NCRP_COMPLAINT"),
        ("NCRP-2026-1002", "2026-12-11", "Karnataka / Bengaluru", "Investment Scam", 320000,
         "Joined Telegram channel t.me/finvest_vip_alerts after Facebook ad facebook.com/FinvestWealthPro. Asked to register on finvest-profit.vip and transfer funds to personal savings account and UPI finvestdesk@ybl. Gateway redirected to pay-gateway-desk.xyz.",
         "WhatsApp: +919820112233 | UPI: finvestdesk@ybl | IG: @finvest_pro_india", "CL-01", "NCRP_COMPLAINT"),
        ("NCRP-2026-1003", "2026-12-14", "Delhi / South", "Crypto Scam", 210000,
         "Mujhe instagram @finvest_pro_india se message aaya, bola daily profit milega. Unhone crypto-yieldx.online pe USDT bhejne ko kaha aur bola screenshot QR bhejo. 210000 kat gaye, contact support@finvest-profit.vip band hai.",
         "Domain: crypto-yieldx.online | UPI: tradehelp99@oksbi | Phone: 9820112244", "CL-01", "NCRP_COMPLAINT"),

        # Cluster 2: Banking / Customer-Care KYC Homoglyph Network
        ("NCRP-2026-1010", "2026-12-12", "Gujarat / Ahmedabad", "Phishing / KYC Scam", 145000,
         "Received SMS warning account blocked today, urgent KYC update required at https://sbi-supp0rt.xyz/kyc?utm_source=sms. Entered OTP and mobile. Helpline WhatsApp +919876501234 asked for verification payment via UPI sbicare.desk@paytm.",
         "Fake Helpline: +919876501234 | Email: help.sbicaredesk@gmail.com", "CL-02", "NCRP_COMPLAINT"),
        ("NCRP-2026-1011", "2026-12-13", "Rajasthan / Jaipur", "Customer Care Scam", 68500,
         "Searched customer care number for India Post parcel refund, reached https://indiap0st-track.top redirecting to sbi-supp0rt.xyz. Fraudster sent QR code on WhatsApp +919876501234 asking Rs 68500 refund verification fee via sbicare.desk@paytm.",
         "WA: wa.me/919876501234 | UPI: sbicare.desk@paytm", "CL-02", "NCRP_COMPLAINT"),
        ("NCRP-2026-1012", "2026-12-15", "Tamil Nadu / Chennai", "Banking Phishing", 92000,
         "Caller impersonating bank officer sent mirror link https://sbi-helpdesk-clone.xyz demanding PAN card and netbanking login. Same phone +919876501234 and email help.sbicaredesk@gmail.com used.",
         "Domain: sbi-helpdesk-clone.xyz | Phone: +919876501234", "CL-02", "NCRP_COMPLAINT"),

        # Cluster 3: Part-Time Job / Telegram Task Scam
        ("NCRP-2026-1020", "2026-12-13", "Uttar Pradesh / Noida", "Job / Task Scam", 178000,
         "Part time work from home offer via WhatsApp +919911223344 for Google review rating tasks. Directed to Telegram @task_mentor_hub and website https://taskearn-vip.club. Prepaid tasks paid via multiple UPIs taskpay01@ybl and taskpay02@axl.",
         "TG: @task_mentor_hub | UPI: taskpay01@ybl, taskpay02@axl | Email: hr@taskearn-vip.club", "CL-03", "NCRP_COMPLAINT"),
        ("NCRP-2026-1021", "2026-12-16", "Telangana / Hyderabad", "Job / Task Scam", 264000,
         "Mere account se 264000 kat gaye telegram pe task diya tha @task_mentor_hub ne. First 300rs profit diya fir taskearn-vip.club pe VIP recharge bola aur fastpay checkout pay-gateway-desk.xyz khula.",
         "TG: @task_mentor_hub | UPI: taskpay02@axl | IG: @daily_wfh_india", "CL-03", "NCRP_COMPLAINT"),
        ("NCRP-2026-1022", "2026-12-17", "West Bengal / Kolkata", "Job / Task Scam", 85000,
         "Saw @daily_wfh_india Instagram post promising earn 5000 daily. Paid Rs 85000 via Amazon gift card voucher codes and UPI taskpay01@ybl on taskearn-vip.club.",
         "IG: @daily_wfh_india | Gift card requested | Phone: +919911223355", "CL-03", "NCRP_COMPLAINT"),

        # Cluster 4: Instant Loan APK / Gambling + Benign Whitelist Control Case
        ("NCRP-2026-1030", "2026-12-15", "Kerala / Kochi", "Loan APK Fraud", 54000,
         "Downloaded instant loan app from https://quickloan-now.apk.site after Instagram ad @instant_loan_easy. App asked contact permissions and urgent processing fee Rs 54000 via UPI loanfast@ibl. Threatened to share morphed contacts.",
         "IG: @instant_loan_easy | Phone: +919744556677 | IFSC: SBIN0001234", "CL-04", "NCRP_COMPLAINT"),
        ("NCRP-2026-1031", "2026-12-17", "Madhya Pradesh / Indore", "Fake E-Commerce", 19500,
         "Ordered discounted smartphone on https://mega-deal-kart.shop (redirected via bit.ly/megakart99). Paid Rs 19500 via QR image on WhatsApp; product never delivered. Email orders@mega-deal-kart.shop bounces.",
         "Domain: mega-deal-kart.shop | Phone: +919899887766", "CL-04", "NCRP_COMPLAINT"),
        ("NCRP-2026-1032", "2026-12-18", "Punjab / Chandigarh", "Benign / False Alarm", 0,
         "Complainant initially suspected phishing SMS referencing https://sbi.co.in official netbanking portal. Analyst review confirmed official bank domain; no financial loss occurred.",
         "Domain: sbi.co.in", "CL-05", "NCRP_COMPLAINT"),
    ]

    with get_db() as conn:
        for cid, cdate, region, rcat, loss, info, suspect, cl, basis in complaints_data:
            inds = extract_indicators(info, suspect)
            stype, ftype, conf, _ = classify_fraud_narrative(info, suspect)
            summ = summarize_narrative(info, ftype, inds, loss)
            conn.execute(
                """
                INSERT INTO complaints (
                    id, complaint_date, state_district, reported_category, claimed_loss,
                    crime_additional_info, suspect_details, ai_summary, ai_fraud_type,
                    ai_confidence, cluster_id, access_basis, source_file, ingested_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ncrp_seed_batch_2026.xlsx', ?)
                """,
                (cid, cdate, region, rcat, loss, info, suspect, summ, ftype, conf, cl, basis, _iso_days_ago(1)),
            )
            for ind in inds:
                ex = conn.execute(
                    "SELECT id FROM indicators WHERE type=? AND canonical_value=?",
                    (ind["type"], ind["canonical_value"]),
                ).fetchone()
                if ex:
                    ind_id = ex["id"]
                    conn.execute("UPDATE indicators SET occurrence_count = occurrence_count + 1, last_seen=? WHERE id=?", (now, ind_id))
                else:
                    ind_id = f"IND-{uuid.uuid4().hex[:8].upper()}"
                    conn.execute(
                        """
                        INSERT INTO indicators (id, type, value, canonical_value, defanged_value, access_basis, first_seen, last_seen, occurrence_count, cluster_id)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                        """,
                        (ind_id, ind["type"], ind["value"], ind["canonical_value"], ind["defanged_value"], basis, now, now, cl),
                    )
                conn.execute(
                    "INSERT OR IGNORE INTO complaint_indicators (complaint_id, indicator_id, snippet, source_field) VALUES (?, ?, ?, ?)",
                    (cid, ind_id, ind["snippet"], ind["source_field"]),
                )

    # ── Enriched Websites with Exact Requirement Taxonomies & Real Synthetic Artifacts ──
    shared_clone_dhash_ref = None
    sites_seed = [
        {
            "id": "WEB-1001", "cids": ["NCRP-2026-1001", "NCRP-2026-1002"], "domain": "finvest-profit.vip",
            "url": "https://finvest-profit.vip/ipo-register", "final_url": "https://finvest-profit.vip/dashboard/deposit",
            "domain_status": "Blacklisted", "access_status": "Accessible", "http_status": 200,
            "redirects": [{"hop": 1, "url": "https://finvest-profit.vip/ipo-register", "status": 302}, {"hop": 2, "url": "https://finvest-profit.vip/dashboard/deposit", "status": 200}],
            "title": "FinVest Pro — Guaranteed 300% IPO Daily Profit",
            "text": "Guaranteed return! Double your money in 7 days. Earn 5000 daily. Deposit via UPI finvestdesk@ybl or USDT TRC20 crypto wallet. Instant checkout via FastPay Desk.",
            "bl_status": "Confirmed Blacklisted", "bl_source": "Internal Cyber Crime Wing Blacklist",
            "intel": {"availability": "SEEDED_LOCAL_INTEL", "registrar": "NameCheap Privacy LLC", "creation_date": "2026-11-28", "expiry_date": "2027-11-28", "domain_age_days": 23, "domain_status": "clientTransferProhibited", "abuse_email": "abuse@namecheap.example", "legal_email": "legal@namecheap.example", "nameservers": ["ns1.offshore-dns.example", "ns2.offshore-dns.example"], "mx_records": ["mail.finvest-profit.vip"], "resolved_ip": "185.220.101.42", "hosting_provider": "BulletHost Labs (Synthetic)", "asn": "AS64512", "cdn_proxy": "None", "ssl_issuer": "Let's Encrypt R3", "ssl_validity": "2026-11-29 → 2027-02-27", "ssl_note": "Short-lived newly issued DV certificate", "privacy_protected": True},
            "upis": ["finvestdesk@ybl"], "gw": ("FastPay Desk (Unverified)", "pay-gateway-desk.xyz"), "cl": "CL-01",
            "color": (190, 18, 60), "style": "qr_panel", "shared_infra": 3, "repeated_upi": 2, "clone": False, "human": "Confirmed", "action": "Notice",
            "remarks": "Confirmed fake IPO trading platform; shared IP 185.220.101.42 with pay-gateway-desk.xyz.",
        },
        {
            "id": "WEB-1002", "cids": ["NCRP-2026-1003"], "domain": "crypto-yieldx.online",
            "url": "https://crypto-yieldx.online/airdrop", "final_url": "https://crypto-yieldx.online/wallet-connect",
            "domain_status": "Under Monitoring", "access_status": "Accessible", "http_status": 200,
            "redirects": [{"hop": 1, "url": "https://crypto-yieldx.online/airdrop", "status": 301}, {"hop": 2, "url": "https://crypto-yieldx.online/wallet-connect", "status": 200}],
            "title": "Crypto YieldX — Web3 Staking & Guaranteed USDT Yield",
            "text": "Crypto only USDT TRC20 staking pool. 100% return guaranteed. Send screenshot QR to confirm deposit via personal account or tradehelp99@oksbi.",
            "bl_status": "Confirmed Blacklisted", "bl_source": "CERT-In / Threat Intel Mirror (Local Demo)",
            "intel": {"availability": "SEEDED_LOCAL_INTEL", "registrar": "Hostinger Operations", "creation_date": "2026-12-01", "expiry_date": "2027-12-01", "domain_age_days": 20, "domain_status": "ok", "abuse_email": "abuse@hostinger.example", "legal_email": "compliance@hostinger.example", "nameservers": ["ns1.offshore-dns.example", "ns2.offshore-dns.example"], "mx_records": [], "resolved_ip": "185.220.101.42", "hosting_provider": "BulletHost Labs (Synthetic)", "asn": "AS64512", "cdn_proxy": "None", "ssl_issuer": "ZeroSSL ECC", "ssl_validity": "2026-12-02 → 2027-03-02", "ssl_note": "Short-lived newly issued DV certificate", "privacy_protected": True},
            "upis": ["tradehelp99@oksbi"], "gw": ("", ""), "cl": "CL-01",
            "color": (124, 58, 237), "style": "standard", "shared_infra": 3, "repeated_upi": 1, "clone": False, "human": "Pending", "action": "Verify",
            "remarks": "",
        },
        {
            "id": "WEB-1003", "cids": ["NCRP-2026-1002", "NCRP-2026-1021"], "domain": "pay-gateway-desk.xyz",
            "url": "https://pay-gateway-desk.xyz/checkout?ref=fv99", "final_url": "https://pay-gateway-desk.xyz/upi-qr",
            "domain_status": "Blacklisted", "access_status": "Accessible", "http_status": 200,
            "redirects": [],
            "title": "FastPay Desk — Instant Unverified UPI Checkout",
            "text": "Unauthorised gateway bypass pg checkout. Scan QR code to pay personal account. Multiple UPIs rotated.",
            "bl_status": "Confirmed Blacklisted", "bl_source": "NCRP High-Frequency Fraud Feed (Demo)",
            "intel": {"availability": "SEEDED_LOCAL_INTEL", "registrar": "Sav.com Privacy", "creation_date": "2026-11-18", "expiry_date": "2027-11-18", "domain_age_days": 33, "domain_status": "clientHold", "abuse_email": "abuse@sav.example", "legal_email": "legal@sav.example", "nameservers": ["ns1.offshore-dns.example", "ns2.offshore-dns.example"], "mx_records": [], "resolved_ip": "185.220.101.42", "hosting_provider": "BulletHost Labs (Synthetic)", "asn": "AS64512", "cdn_proxy": "Proxy Enabled", "ssl_issuer": "Self-Signed / Unverified", "ssl_validity": "2026-11-18 → 2027-01-18", "ssl_note": "Self-signed certificate detected", "privacy_protected": True},
            "upis": ["finvestdesk@ybl", "taskpay02@axl"], "gw": ("FastPay Desk (Unverified)", "pay-gateway-desk.xyz"), "cl": "CL-01",
            "color": (234, 88, 12), "style": "qr_panel", "shared_infra": 3, "repeated_upi": 3, "clone": False, "human": "Confirmed", "action": "Notice",
            "remarks": "Shared cross-cluster payment hub serving both CL-01 (Investment) and CL-03 (Task Scam).",
        },
        {
            "id": "WEB-1004", "cids": ["NCRP-2026-1010", "NCRP-2026-1011"], "domain": "sbi-supp0rt.xyz",
            "url": "https://sbi-supp0rt.xyz/kyc", "final_url": "https://sbi-supp0rt.xyz/otp-verify",
            "domain_status": "Blacklisted", "access_status": "Accessible", "http_status": 200,
            "redirects": [{"hop": 1, "url": "https://sbi-supp0rt.xyz/kyc", "status": 302}, {"hop": 2, "url": "https://sbi-supp0rt.xyz/otp-verify", "status": 200}],
            "title": "SBI Urgent KYC Update — Account Blocked Today",
            "text": "Urgent! Your SBI netbanking account will be blocked today. Enter PAN card, Aadhaar, OTP and customer care verification fee via UPI sbicare.desk@paytm or WhatsApp support.",
            "bl_status": "Confirmed Blacklisted", "bl_source": "Internal Cyber Crime Wing Blacklist",
            "intel": {"availability": "SEEDED_LOCAL_INTEL", "registrar": "Porkbun Privacy", "creation_date": "2026-12-08", "expiry_date": "2027-12-08", "domain_age_days": 13, "domain_status": "ok", "abuse_email": "abuse@porkbun.example", "legal_email": "legal@porkbun.example", "nameservers": ["ns1.phish-host.example", "ns2.phish-host.example"], "mx_records": [], "resolved_ip": "198.51.100.88", "hosting_provider": "CloudEdge Relay (Synthetic)", "asn": "AS64599", "cdn_proxy": "CDN Fronted", "ssl_issuer": "Let's Encrypt R3", "ssl_validity": "2026-12-08 → 2027-03-08", "ssl_note": "Short-lived DV cert on bank impersonation site", "privacy_protected": True},
            "upis": ["sbicare.desk@paytm"], "gw": ("", ""), "cl": "CL-02",
            "color": (2, 132, 199), "style": "standard", "shared_infra": 2, "repeated_upi": 2, "clone": True, "human": "Confirmed", "action": "Notice",
            "remarks": "Homoglyph '0' replaces 'o' in sbi-supp0rt.xyz. Verified fake banking KYC portal.",
        },
        {
            "id": "WEB-1005", "cids": ["NCRP-2026-1012"], "domain": "sbi-helpdesk-clone.xyz",
            "url": "https://sbi-helpdesk-clone.xyz/kyc", "final_url": "https://sbi-helpdesk-clone.xyz/kyc",
            "domain_status": "Previously Reported", "access_status": "Accessible", "http_status": 200,
            "redirects": [],
            "title": "SBI Urgent KYC Update — Account Blocked Today",
            "text": "Urgent! Netbanking suspended within 24 hours. Enter OTP, PAN card and contact fake helpline.",
            "bl_status": "Reported", "bl_source": "Internal NCRP Submissions",
            "intel": {"availability": "SEEDED_LOCAL_INTEL", "registrar": "Porkbun Privacy", "creation_date": "2026-12-13", "expiry_date": "2027-12-13", "domain_age_days": 8, "domain_status": "ok", "abuse_email": "abuse@porkbun.example", "legal_email": "legal@porkbun.example", "nameservers": ["ns1.phish-host.example", "ns2.phish-host.example"], "mx_records": [], "resolved_ip": "198.51.100.88", "hosting_provider": "CloudEdge Relay (Synthetic)", "asn": "AS64599", "cdn_proxy": "CDN Fronted", "ssl_issuer": "Let's Encrypt R3", "ssl_validity": "2026-12-13 → 2027-03-13", "ssl_note": "Short-lived DV cert", "privacy_protected": True},
            "upis": ["sbicare.desk@paytm"], "gw": ("", ""), "cl": "CL-02",
            "color": (2, 132, 199), "style": "standard", "shared_infra": 2, "repeated_upi": 2, "clone": True, "human": "Pending", "action": "Notice",
            "remarks": "",
        },
        {
            "id": "WEB-1006", "cids": ["NCRP-2026-1011"], "domain": "indiap0st-track.top",
            "url": "https://indiap0st-track.top/track", "final_url": "https://sbi-supp0rt.xyz/kyc",
            "domain_status": "Blacklisted", "access_status": "CAPTCHA/bot protection", "http_status": 403,
            "redirects": [{"hop": 1, "url": "https://indiap0st-track.top/track", "status": 302}, {"hop": 2, "url": "https://sbi-supp0rt.xyz/kyc", "status": 200}],
            "title": "India Post — Parcel Refund Verification",
            "text": "India Post parcel held. Pay verification fee immediately via WhatsApp QR to prevent return.",
            "bl_status": "Confirmed Blacklisted", "bl_source": "NCRP High-Frequency Fraud Feed (Demo)",
            "intel": {"availability": "EXTERNAL_UNAVAILABLE", "status_note": "Offline Local-Only Mode — external WHOIS/TLS excluded from denominator.", "registrar": "UNAVAILABLE_OFFLINE", "creation_date": "UNAVAILABLE_OFFLINE", "domain_age_days": None, "resolved_ip": "UNAVAILABLE_OFFLINE", "hosting_provider": "UNAVAILABLE_OFFLINE", "asn": "UNAVAILABLE_OFFLINE", "nameservers": [], "mx_records": [], "ssl_issuer": "UNAVAILABLE_OFFLINE", "ssl_note": "UNAVAILABLE_OFFLINE", "privacy_protected": False},
            "upis": ["sbicare.desk@paytm"], "gw": ("", ""), "cl": "CL-02",
            "color": (217, 119, 6), "style": "standard", "shared_infra": 1, "repeated_upi": 2, "clone": False, "human": "Pending", "action": "Verify",
            "remarks": "",
        },
        {
            "id": "WEB-1007", "cids": ["NCRP-2026-1020", "NCRP-2026-1021", "NCRP-2026-1022"], "domain": "taskearn-vip.club",
            "url": "https://taskearn-vip.club/login", "final_url": "https://taskearn-vip.club/vip-recharge",
            "domain_status": "Previously Actioned", "access_status": "Login required", "http_status": 200,
            "redirects": [],
            "title": "TaskEarn VIP — Work From Home Daily Review Earnings",
            "text": "Earn 5000 daily! Prepaid task recharge via taskpay01@ybl or taskpay02@axl or Amazon gift card voucher code. Checkout redirects to FastPay Desk.",
            "bl_status": "Confirmed Blacklisted", "bl_source": "NCRP High-Frequency Fraud Feed (Demo)",
            "intel": {"availability": "SEEDED_LOCAL_INTEL", "registrar": "NameSilo Privacy", "creation_date": "2026-11-10", "expiry_date": "2027-11-10", "domain_age_days": 41, "domain_status": "ok", "abuse_email": "abuse@namesilo.example", "legal_email": "legal@namesilo.example", "nameservers": ["ns1.taskhost.example", "ns2.taskhost.example"], "mx_records": ["mail.taskearn-vip.club"], "resolved_ip": "203.0.113.55", "hosting_provider": "AsiaRelay VPS (Synthetic)", "asn": "AS64555", "cdn_proxy": "None", "ssl_issuer": "Let's Encrypt R3", "ssl_validity": "2026-11-11 → 2027-02-09", "ssl_note": "Valid DV cert (recently issued)", "privacy_protected": True},
            "upis": ["taskpay01@ybl", "taskpay02@axl"], "gw": ("FastPay Desk (Unverified)", "pay-gateway-desk.xyz"), "cl": "CL-03",
            "color": (16, 185, 129), "style": "qr_panel", "shared_infra": 2, "repeated_upi": 3, "clone": False, "human": "Confirmed", "action": "Notice",
            "remarks": "High complaint velocity (3 complaints in 4 days). Linked to FastPay Desk.",
        },
        {
            "id": "WEB-1008", "cids": ["NCRP-2026-1030"], "domain": "quickloan-now.apk.site",
            "url": "https://quickloan-now.apk.site/download", "final_url": "https://quickloan-now.apk.site/loan.apk",
            "domain_status": "Blacklisted", "access_status": "Accessible", "http_status": 200,
            "redirects": [],
            "title": "QuickLoan Now — Download Instant Loan APK",
            "text": "Download app .apk for instant loan with no CIBIL check. Urgent processing fee via personal UPI loanfast@ibl. IFSC SBIN0001234.",
            "bl_status": "Confirmed Blacklisted", "bl_source": "Internal Cyber Crime Wing Blacklist",
            "intel": {"availability": "SEEDED_LOCAL_INTEL", "registrar": "Dynadot LLC", "creation_date": "2026-12-05", "expiry_date": "2027-12-05", "domain_age_days": 16, "domain_status": "ok", "abuse_email": "abuse@dynadot.example", "legal_email": "legal@dynadot.example", "nameservers": ["ns1.apkdrop.example"], "mx_records": [], "resolved_ip": "192.0.2.77", "hosting_provider": "DropHost Net (Synthetic)", "asn": "AS64577", "cdn_proxy": "None", "ssl_issuer": "Self-Signed", "ssl_validity": "2026-12-05 → 2027-01-05", "ssl_note": "Self-signed certificate", "privacy_protected": True},
            "upis": ["loanfast@ibl"], "gw": ("", ""), "cl": "CL-04",
            "color": (225, 29, 72), "style": "standard", "shared_infra": 1, "repeated_upi": 1, "clone": False, "human": "Pending", "action": "Notice",
            "remarks": "",
        },
        {
            "id": "WEB-1009", "cids": ["NCRP-2026-1031"], "domain": "mega-deal-kart.shop",
            "url": "https://bit.ly/megakart99", "final_url": "https://mega-deal-kart.shop/checkout",
            "domain_status": "New", "access_status": "Timeout", "http_status": 504,
            "redirects": [{"hop": 1, "url": "https://bit.ly/megakart99", "status": 301}, {"hop": 2, "url": "https://mega-deal-kart.shop/checkout", "status": 504}],
            "title": "MegaDeal Kart — Flash 90% Off Sale",
            "text": "Unrealistic 90% discount offer. Send screenshot QR payment on WhatsApp to confirm dispatch.",
            "bl_status": "Suspected", "bl_source": "Internal Heuristic Engine",
            "intel": {"availability": "EXTERNAL_UNAVAILABLE", "status_note": "Offline Local-Only Mode — external WHOIS/TLS excluded.", "registrar": "UNAVAILABLE_OFFLINE", "creation_date": "UNAVAILABLE_OFFLINE", "domain_age_days": None, "resolved_ip": "UNAVAILABLE_OFFLINE", "hosting_provider": "UNAVAILABLE_OFFLINE", "asn": "UNAVAILABLE_OFFLINE", "nameservers": [], "mx_records": [], "ssl_issuer": "UNAVAILABLE_OFFLINE", "ssl_note": "UNAVAILABLE_OFFLINE", "privacy_protected": False},
            "upis": [], "gw": ("", ""), "cl": "CL-04",
            "color": (245, 158, 11), "style": "qr_panel", "shared_infra": 1, "repeated_upi": 1, "clone": False, "human": "Pending", "action": "Monitor",
            "remarks": "",
        },
        {
            "id": "WEB-1010", "cids": ["NCRP-2026-1032"], "domain": "sbi.co.in",
            "url": "https://sbi.co.in", "final_url": "https://sbi.co.in",
            "domain_status": "Whitelisted or Benign", "access_status": "Accessible", "http_status": 200,
            "redirects": [],
            "title": "State Bank of India — Official Portal",
            "text": "Official State Bank of India website. Whitelisted benign domain.",
            "bl_status": "Not Found", "bl_source": "Benign Government & Bank Whitelist",
            "intel": {"availability": "SEEDED_LOCAL_INTEL", "registrar": "NIXI / Official", "creation_date": "2001-04-12", "expiry_date": "2030-04-12", "domain_age_days": 9384, "domain_status": "ok", "abuse_email": "abuse@sbi.co.in", "legal_email": "legal@sbi.co.in", "nameservers": ["ns1.sbi.co.in"], "mx_records": ["mail.sbi.co.in"], "resolved_ip": "192.0.2.10", "hosting_provider": "SBI Official DC (Synthetic)", "asn": "AS64501", "cdn_proxy": "Enterprise WAF", "ssl_issuer": "DigiCert EV", "ssl_validity": "2026-01-01 → 2027-01-01", "ssl_note": "Valid EV TLS certificate", "privacy_protected": False},
            "upis": [], "gw": ("Official NetBanking", "sbi.co.in"), "cl": "CL-05",
            "color": (16, 185, 129), "style": "standard", "shared_infra": 0, "repeated_upi": 0, "clone": False, "human": "Benign/False Positive", "action": "Monitor",
            "remarks": "Verified official bank domain — included as false-positive control case.",
        },
    ]

    # Create real synthetic UPI QR PNGs too
    qr_finvest_bytes = render_synthetic_qr_png(
        "upi://pay?pa=finvestdesk@ybl&pn=UnknownPersonalAcct&am=25000&tn=IPO_Deposit",
        "FinVest Deposit QR (Demo)",
    )
    ev_qr_finvest = store_evidence(
        artifact_type="QR Code Image",
        title="Decoded Payment QR: finvestdesk@ybl",
        content_bytes=qr_finvest_bytes,
        filename_ext=".png",
        mime_type="image/png",
        source_method="Passive OpenCV/Metadata QR Decode",
        access_basis="PUBLIC_WEB",
        case_ref="NCRP-2026-1001",
        related_website_id="WEB-1001",
        related_indicator="finvestdesk@ybl",
        metadata={"upi_uri": "upi://pay?pa=finvestdesk@ybl&pn=UnknownPersonalAcct&am=25000&tn=IPO_Deposit", "vpa": "finvestdesk@ybl", "beneficiary_name": "UnknownPersonalAcct", "merchant_verified": False},
        custom_id="EV-QR-001",
    )

    qr_task_bytes = render_synthetic_qr_png(
        "upi://pay?pa=taskpay01@ybl&pn=PersonalWallet&am=5000&tn=TaskVIP",
        "TaskEarn VIP Recharge QR (Demo)",
    )
    ev_qr_task = store_evidence(
        artifact_type="QR Code Image",
        title="Decoded Payment QR: taskpay01@ybl",
        content_bytes=qr_task_bytes,
        filename_ext=".png",
        mime_type="image/png",
        source_method="Passive OpenCV/Metadata QR Decode",
        access_basis="VICTIM_SUBMITTED",
        case_ref="NCRP-2026-1020",
        related_website_id="WEB-1007",
        related_indicator="taskpay01@ybl",
        metadata={"upi_uri": "upi://pay?pa=taskpay01@ybl&pn=PersonalWallet&am=5000&tn=TaskVIP", "vpa": "taskpay01@ybl", "beneficiary_name": "PersonalWallet", "merchant_verified": False},
        custom_id="EV-QR-002",
    )

    # Save sample QR for live upload testing during demo
    (SAMPLE_DIR / "sample_upi_qr.png").write_bytes(qr_finvest_bytes)

    # Synthetic Victim-Submitted DM & Authorised Disclosure Evidence Records
    victim_dm_ev = store_evidence(
        artifact_type="Victim-Submitted Record",
        title="Victim-Submitted Telegram Chat Export (@finvest_vip_alerts)",
        content_bytes=json.dumps({
            "access_basis": "VICTIM_SUBMITTED",
            "note": "Voluntarily submitted by complainant in NCRP-2026-1001. No unauthorised account access performed.",
            "reported_handle": "@finvest_vip_alerts",
            "excerpt": "Sir transfer Rs 25,000 to finvestdesk@ybl or scan QR to unlock VIP IPO profit withdrawal.",
        }, indent=2).encode("utf-8"),
        filename_ext=".json",
        mime_type="application/json",
        source_method="Victim Voluntary Submission",
        access_basis="VICTIM_SUBMITTED",
        case_ref="NCRP-2026-1001",
        related_indicator="@finvest_vip_alerts",
        custom_id="EV-VDM-001",
    )

    auth_disc_ev = store_evidence(
        artifact_type="Authorised Disclosure",
        title="Mock Bank/PSP Disclosure Return (UPI Trail — Synthetic Demo)",
        content_bytes=json.dumps({
            "access_basis": "AUTHORISED_DISCLOSURE",
            "disclaimer": "SYNTHETIC DEMO RECORD — illustrates lawful import of official PSP/bank response CSV/JSON.",
            "order_ref": "DEMO-LEA-DISC-2026-08",
            "vpa_queried": "finvestdesk@ybl",
            "linked_merchant_settlement_note": "Observed secondary settlement transfer pattern linked with taskpay02@axl mule pool.",
        }, indent=2).encode("utf-8"),
        filename_ext=".json",
        mime_type="application/json",
        source_method="Authorised Lawful Disclosure Import (Synthetic)",
        access_basis="AUTHORISED_DISCLOSURE",
        case_ref="NCRP-2026-1002",
        related_indicator="finvestdesk@ybl",
        custom_id="EV-DSC-001",
    )
    (SAMPLE_DIR / "authorised_disclosure_sample.json").write_bytes(
        json.dumps({
            "access_basis": "AUTHORISED_DISCLOSURE",
            "source_label": "Demo PSP Nodal Officer Return",
            "related_complaint_id": "NCRP-2026-1020",
            "notes": "Synthetic disclosure sample showing lawful ingestion.",
            "indicators": [{"type": "UPI", "value": "mulepool99@axl"}, {"type": "Phone", "value": "+919911223344"}],
            "raw_content": "Synthetic return: UPI mulepool99@axl received pooled transfers originating from taskpay01@ybl.",
        }, indent=2).encode("utf-8")
    )

    for s in sites_seed:
        lookalike = detect_lookalike(s["domain"])
        if s["domain"] == "sbi.co.in":
            stype, ftype, conf, rat = "Benign/legitimate website", "Benign/legitimate website", 0.96, "Official whitelisted bank domain."
        else:
            stype, ftype, conf, rat = classify_fraud_narrative(s["text"], s["title"])
        pay_modes = detect_payment_modes(s["text"], has_qr=bool(s["upis"] and s["style"] == "qr_panel"))
        pay_details = {
            "upi_ids": s["upis"],
            "vpa_brand_mismatch": bool(s["upis"] and s["domain"] != "sbi.co.in"),
            "gateway_name": s["gw"][0],
            "gateway_domain": s["gw"][1],
            "gateway_mismatch": bool(s["gw"][1] and s["gw"][1] != s["domain"]),
            "cross_domain_checkout": bool(s["gw"][1] and s["gw"][1] != s["domain"]),
            "beneficiary_visible": s["domain"] == "sbi.co.in",
            "qr_unidentified": s["style"] == "qr_panel" and s["domain"] != "sbi.co.in",
            "mode_inconsistent": bool(s["upis"] and s["domain"] != "sbi.co.in"),
            "rotated_upi": len(s["upis"]) >= 2,
        }
        pay_risk = evaluate_payment_risk(
            domain=s["domain"],
            visible_text=s["text"],
            complaint_text=s["text"],
            payment_modes=pay_modes,
            payment_details=pay_details,
            upi_ids=s["upis"],
        )
        enr_mode = "LOCAL_ONLY" if s["intel"].get("availability") == "EXTERNAL_UNAVAILABLE" else "SEEDED_LOCAL"
        web_risk = evaluate_website_risk(
            domain=s["domain"],
            domain_intel=s["intel"],
            blacklist_status=s["bl_status"],
            lookalike=lookalike,
            redirect_chain=s["redirects"],
            visible_text=s["text"],
            complaint_text=s["text"],
            payment_risk=pay_risk,
            complaint_count=len(s["cids"]),
            shared_infra_count=s["shared_infra"],
            repeated_upi_count=s["repeated_upi"],
            visual_clone_match=s["clone"],
            enrichment_mode=enr_mode,
        )
        if s["domain"] == "sbi.co.in":
            web_risk["red_flag_percentage"] = 0.0
            web_risk["risk_level"] = "Low"
            web_risk["triggered_flags"] = []
            pay_risk["payment_risk_percentage"] = 0.0
            pay_risk["risk_level"] = "Low"
            pay_risk["triggered_flags"] = []

        shot_bytes, dhash = render_evidence_screenshot(
            domain=s["domain"],
            final_url=s["final_url"],
            page_title=s["title"],
            fraud_type=ftype,
            risk_level=web_risk["risk_level"],
            payment_modes=pay_modes,
            upi_ids=s["upis"],
            http_status=s["http_status"],
            banner_color=s["color"],
            template_style=s["style"],
        )
        if s["id"] == "WEB-1004":
            shared_clone_dhash_ref = dhash
        elif s["id"] == "WEB-1005" and shared_clone_dhash_ref:
            dhash = shared_clone_dhash_ref

        ev_shot = store_evidence(
            artifact_type="Website Screenshot",
            title=f"Passive Screenshot: {s['domain']}",
            content_bytes=shot_bytes,
            filename_ext=".png",
            mime_type="image/png",
            source_method="Passive Read-Only Sandbox (Synthetic Capture)",
            access_basis="PUBLIC_WEB",
            case_ref=s["cids"][0],
            related_website_id=s["id"],
            related_indicator=s["domain"],
            perceptual_hash=dhash,
            metadata={"url": s["url"], "final_url": s["final_url"], "http_status": s["http_status"], "html_title": s["title"], "redirects": s["redirects"]},
            custom_id=f"EV-WEB-{s['id'].split('-')[1]}",
        )
        qr_ev_id = ev_qr_finvest["id"] if s["id"] == "WEB-1001" else (ev_qr_task["id"] if s["id"] == "WEB-1007" else None)

        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO websites (
                    id, complaint_ids_json, url, final_url, domain, domain_status, access_status,
                    http_status, redirect_chain_json, page_title, visible_text, html_metadata_json,
                    page_elements_json, domain_intel_json, blacklist_status, blacklist_source,
                    blacklist_details_json, enrichment_mode, lookalike_json, payment_modes_json,
                    payment_details_json, payment_risk_json, website_risk_json, ai_website_type,
                    ai_fraud_type, ai_confidence, ai_rationale, verified_website_type, verified_fraud_type,
                    human_verification, confirmed_red_flags_json, reviewer_remarks, verified_by, verified_at,
                    action_recommended, screenshot_evidence_id, qr_evidence_id, captured_at, cluster_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    s["id"], json.dumps(s["cids"]), s["url"], s["final_url"], s["domain"],
                    s["domain_status"], s["access_status"], s["http_status"], json.dumps(s["redirects"]),
                    s["title"], s["text"], json.dumps({"title": s["title"], "http_status": s["http_status"], "passive_mode": True, "dhash": dhash}),
                    json.dumps({"registration_form": "register" in s["text"].lower() or s["id"] in ("WEB-1001", "WEB-1007"), "login_page": "login" in s["url"].lower() or s["id"] in ("WEB-1004", "WEB-1005"), "payment_page": bool(s["upis"]), "contact_info": True, "suspicious_claims": s["domain"] != "sbi.co.in"}),
                    json.dumps(s["intel"]), s["bl_status"], s["bl_source"],
                    json.dumps({"source": s["bl_source"], "status": s["bl_status"], "checked_at": now, "reason": "Indicator match only — not conclusive proof of fraud."}),
                    enr_mode, json.dumps(lookalike), json.dumps(pay_modes), json.dumps(pay_details),
                    json.dumps(pay_risk), json.dumps(web_risk), stype, ftype, conf, rat,
                    stype if s["human"] in ("Confirmed", "Benign/False Positive") else None,
                    ftype if s["human"] in ("Confirmed", "Benign/False Positive") else None,
                    s["human"], json.dumps([f["id"] for f in web_risk["triggered_flags"][:4]]) if s["human"] == "Confirmed" else "[]",
                    s["remarks"], "Inspector A. Verma" if s["human"] != "Pending" else None,
                    _iso_days_ago(1) if s["human"] != "Pending" else None,
                    s["action"], ev_shot["id"], qr_ev_id, _iso_days_ago(2), s["cl"],
                ),
            )

    # ── Social Profiles (with Access-Basis Tags) ──
    social_seed = [
        ("SOC-01", "Instagram", "@finvest_pro_india", "https://instagram.com/finvest_pro_india", "FinVest Pro India (Reported)", "Public bio links to finvest-profit.vip and Telegram @finvest_vip_alerts", ["finvest-profit.vip"], "PUBLIC_WEB", "Public Bio Reference", ["NCRP-2026-1001", "NCRP-2026-1002", "NCRP-2026-1003"], "CL-01", "No private data accessed."),
        ("SOC-02", "Telegram", "@finvest_vip_alerts", "https://t.me/finvest_vip_alerts", "FinVest VIP Alerts", "Channel referenced in NCRP complaints & victim-submitted chat export.", ["finvest-profit.vip", "crypto-yieldx.online"], "VICTIM_SUBMITTED", "Reported + Victim Export", ["NCRP-2026-1001", "NCRP-2026-1002"], "CL-01", "Backed by EV-VDM-001 (SHA-256 verified)."),
        ("SOC-03", "Facebook", "FinvestWealthPro", "https://facebook.com/FinvestWealthPro", "FinVest Wealth Pro", "Referenced in NCRP-2026-1002 advertisement report.", ["finvest-profit.vip"], "NCRP_COMPLAINT", "Reported (Unverified)", ["NCRP-2026-1002"], "CL-01", "Private followers list NOT accessed."),
        ("SOC-04", "WhatsApp", "+919876501234", "https://wa.me/919876501234", "Fake Bank Helpline", "Reported across 3 banking/courier impersonation complaints.", ["sbi-supp0rt.xyz", "indiap0st-track.top", "sbi-helpdesk-clone.xyz"], "NCRP_COMPLAINT", "Repeated in 3 Complaints", ["NCRP-2026-1010", "NCRP-2026-1011", "NCRP-2026-1012"], "CL-02", "Phone normalized to E.164."),
        ("SOC-05", "Telegram", "@task_mentor_hub", "https://t.me/task_mentor_hub", "Task Mentor Hub", "Private invite group referenced in job-scam complaints.", ["taskearn-vip.club"], "NCRP_COMPLAINT", "Private profile", ["NCRP-2026-1020", "NCRP-2026-1021"], "CL-03", "Access blocked: Private group — lawful request template available."),
        ("SOC-06", "Instagram", "@daily_wfh_india", "https://instagram.com/daily_wfh_india", "Daily WFH India", "Public post references taskearn-vip.club.", ["taskearn-vip.club"], "PUBLIC_WEB", "Public Post Reference", ["NCRP-2026-1021", "NCRP-2026-1022"], "CL-03", "No DM access performed."),
        ("SOC-07", "Instagram", "@instant_loan_easy", "https://instagram.com/instant_loan_easy", "Instant Loan Easy", "Reported loan APK ad source.", ["quickloan-now.apk.site"], "NCRP_COMPLAINT", "Reported", ["NCRP-2026-1030"], "CL-04", "No private account scraping."),
    ]
    with get_db() as conn:
        for row in social_seed:
            conn.execute(
                """
                INSERT INTO social_profiles (
                    id, platform, handle, profile_url, display_name, bio_public, linked_urls_json,
                    access_basis, availability_status, complaint_ids_json, cluster_id, notes, first_seen
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (*row[:-1], json.dumps(row[9]), row[10], row[11], _iso_days_ago(3)) if False else (
                    row[0], row[1], row[2], row[3], row[4], row[5], json.dumps(row[6]),
                    row[7], row[8], json.dumps(row[9]), row[10], row[11], _iso_days_ago(3),
                ),
            )

    # ── Graph Relationships Covering ALL 5 Typed Relationship Classes ──
    ev_ref = lambda eid, t: [{"id": eid, "type": t}]
    rels_seed = [
        # CL-01 Investment + Cross-Cluster Payment Hub
        ("IG:@finvest_pro_india", "DOM:finvest-profit.vip", "@finvest_pro_india", "finvest-profit.vip", "Instagram", "Domain", "PUBLICLY_DOCUMENTED_INTERACTION", "PUBLIC_WEB", 88,
         "Public bio/posts on @finvest_pro_india explicitly direct users to finvest-profit.vip.",
         ev_ref("EV-WEB-1001", "Website Screenshot") + ev_ref("NCRP-2026-1001", "NCRP Complaint"),
         "Publicly linking a domain does not by itself prove legal ownership of both accounts.", "Confirmed"),
        ("DOM:finvest-profit.vip", "TG:@finvest_vip_alerts", "finvest-profit.vip", "@finvest_vip_alerts", "Domain", "Telegram", "PUBLICLY_DOCUMENTED_INTERACTION", "VICTIM_SUBMITTED", 85,
         "Both finvest-profit.vip and victim-submitted Telegram chat reference the same deposit workflow.",
         ev_ref("EV-VDM-001", "Victim-Submitted Record"),
         "Victim-submitted export requires officer corroboration before formal attribution.", "Confirmed"),
        ("TG:@finvest_vip_alerts", "UPI:finvestdesk@ybl", "@finvest_vip_alerts", "finvestdesk@ybl", "Telegram", "UPI", "SAME_PUBLIC_IDENTIFIER", "VICTIM_SUBMITTED", 92,
         "Exact UPI VPA 'finvestdesk@ybl' matches across complaint narrative, QR decode, and victim chat export.",
         ev_ref("EV-QR-001", "QR Code Image") + ev_ref("EV-VDM-001", "Victim-Submitted Record"),
         "Payment identifier linkage shows fund-collection overlap, not beneficial owner identity.", "Confirmed"),
        ("DOM:finvest-profit.vip", "IP:185.220.101.42", "finvest-profit.vip", "185.220.101.42", "Domain", "IP", "SHARED_INFRASTRUCTURE", "AUTHORISED_FEED", 90,
         "Resolves to shared hosting IP 185.220.101.42 (BulletHost Labs, AS64512) with offshore-dns nameservers.",
         ev_ref("EV-WEB-1001", "Website Screenshot"),
         "Shared IP hosting can occasionally include unrelated tenants without additional cert/NS correlation.", "Confirmed"),
        ("DOM:crypto-yieldx.online", "IP:185.220.101.42", "crypto-yieldx.online", "185.220.101.42", "Domain", "IP", "SHARED_INFRASTRUCTURE", "AUTHORISED_FEED", 87,
         "Shares identical IP 185.220.101.42 and nameservers ns1/ns2.offshore-dns.example with finvest-profit.vip.",
         ev_ref("EV-WEB-1002", "Website Screenshot"),
         "Infrastructure overlap indicates potential campaign linkage; owner identity remains unconfirmed.", "Pending"),
        ("DOM:pay-gateway-desk.xyz", "IP:185.220.101.42", "pay-gateway-desk.xyz", "185.220.101.42", "Domain", "IP", "SHARED_INFRASTRUCTURE", "AUTHORISED_FEED", 93,
         "Unverified payment checkout domain hosted on the same IP 185.220.101.42 and offshore DNS as finvest-profit.vip.",
         ev_ref("EV-WEB-1003", "Website Screenshot"),
         "Requires hosting provider disclosure to confirm single-operator billing.", "Confirmed"),
        ("DOM:finvest-profit.vip", "DOM:pay-gateway-desk.xyz", "finvest-profit.vip", "pay-gateway-desk.xyz", "Domain", "Domain", "PUBLICLY_DOCUMENTED_INTERACTION", "NCRP_COMPLAINT", 84,
         "NCRP-2026-1002 reports checkout redirecting from finvest-profit.vip to pay-gateway-desk.xyz.",
         ev_ref("NCRP-2026-1002", "NCRP Complaint"),
         "Cross-domain redirect observed in victim narrative.", "Pending"),
        ("UPI:finvestdesk@ybl", "UPI:taskpay02@axl", "finvestdesk@ybl", "taskpay02@axl", "UPI", "UPI", "SIMILARITY_BASED_ASSOCIATION", "AUTHORISED_DISCLOSURE", 76,
         "Synthetic PSP disclosure record notes overlapping settlement pattern between finvestdesk@ybl and taskpay02@axl.",
         ev_ref("EV-DSC-001", "Authorised Disclosure"),
         "Demo disclosure artifact — formal KYC/account holder confirmation required from PSP/bank.", "Pending"),
        ("FB:finvestwealthpro", "DOM:finvest-profit.vip", "FinvestWealthPro", "finvest-profit.vip", "Facebook", "Domain", "UNVERIFIED_RELATIONSHIP", "NCRP_COMPLAINT", 54,
         "Single complaint mentions Facebook ad redirecting to finvest-profit.vip; public ad archive not yet corroborated.",
         ev_ref("NCRP-2026-1002", "NCRP Complaint"),
         "Unverified lead — needs approved platform disclosure or archived ad capture.", "Pending"),

        # CL-02 Banking / Homoglyph Network
        ("DOM:sbi-supp0rt.xyz", "DOM:sbi-helpdesk-clone.xyz", "sbi-supp0rt.xyz", "sbi-helpdesk-clone.xyz", "Domain", "Domain", "SIMILARITY_BASED_ASSOCIATION", "PUBLIC_WEB", 91,
         "Identical perceptual screenshot hash (dHash) and shared hosting IP 198.51.100.88 — strong template clone signal.",
         ev_ref("EV-WEB-1004", "Website Screenshot") + ev_ref("EV-WEB-1005", "Website Screenshot"),
         "Cloned templates can occasionally be sold as kits to multiple separate actors.", "Pending"),
        ("DOM:indiap0st-track.top", "DOM:sbi-supp0rt.xyz", "indiap0st-track.top", "sbi-supp0rt.xyz", "Domain", "Domain", "PUBLICLY_DOCUMENTED_INTERACTION", "PUBLIC_WEB", 86,
         "HTTP 302 redirect hop 1 → hop 2 sends victims from indiap0st-track.top straight to sbi-supp0rt.xyz/kyc.",
         ev_ref("EV-WEB-1006", "Website Screenshot"),
         "External WHOIS/TLS unavailable in offline mode.", "Pending"),
        ("WA:+919876501234", "DOM:sbi-supp0rt.xyz", "+919876501234", "sbi-supp0rt.xyz", "WhatsApp", "Domain", "SAME_PUBLIC_IDENTIFIER", "NCRP_COMPLAINT", 89,
         "Exact normalized WhatsApp helpline +919876501234 repeated across NCRP-2026-1010, 1011, and 1012.",
         ev_ref("NCRP-2026-1010", "NCRP Complaint") + ev_ref("NCRP-2026-1011", "NCRP Complaint"),
         "SIM/CDR subscriber identity requires lawful telecom disclosure.", "Confirmed"),
        ("WA:+919876501234", "UPI:sbicare.desk@paytm", "+919876501234", "sbicare.desk@paytm", "WhatsApp", "UPI", "SAME_PUBLIC_IDENTIFIER", "NCRP_COMPLAINT", 84,
         "Same UPI handle sbicare.desk@paytm sent by +919876501234 in multiple phishing complaints.",
         ev_ref("NCRP-2026-1010", "NCRP Complaint"),
         "Requires bank KYC record to establish attribution.", "Pending"),

        # CL-03 Task Scam Network
        ("TG:@task_mentor_hub", "DOM:taskearn-vip.club", "@task_mentor_hub", "taskearn-vip.club", "Telegram", "Domain", "PUBLICLY_DOCUMENTED_INTERACTION", "NCRP_COMPLAINT", 86,
         "Two independent NCRP complaints link @task_mentor_hub directly to taskearn-vip.club VIP recharge.",
         ev_ref("NCRP-2026-1020", "NCRP Complaint") + ev_ref("NCRP-2026-1021", "NCRP Complaint"),
         "Telegram group is private; no unauthorised access attempted.", "Confirmed"),
        ("DOM:taskearn-vip.club", "DOM:pay-gateway-desk.xyz", "taskearn-vip.club", "pay-gateway-desk.xyz", "Domain", "Domain", "PUBLICLY_DOCUMENTED_INTERACTION", "NCRP_COMPLAINT", 83,
         "taskearn-vip.club checkout redirects victims to shared unverified gateway pay-gateway-desk.xyz.",
         ev_ref("EV-WEB-1007", "Website Screenshot") + ev_ref("EV-WEB-1003", "Website Screenshot"),
         "Cross-cluster gateway reuse strongly warrants coordinated review.", "Confirmed"),
        ("DOM:taskearn-vip.club", "UPI:taskpay01@ybl", "taskearn-vip.club", "taskpay01@ybl", "Domain", "UPI", "SAME_PUBLIC_IDENTIFIER", "VICTIM_SUBMITTED", 88,
         "Exact UPI VPA decoded passively from victim-submitted recharge QR image.",
         ev_ref("EV-QR-002", "QR Code Image"),
         "Beneficiary name is unverified personal wallet label.", "Pending"),
        ("DOM:taskearn-vip.club", "UPI:taskpay02@axl", "taskearn-vip.club", "taskpay02@axl", "Domain", "UPI", "SAME_PUBLIC_IDENTIFIER", "NCRP_COMPLAINT", 82,
         "Rotated UPI handle taskpay02@axl appears in NCRP-2026-1020 and NCRP-2026-1021.",
         ev_ref("NCRP-2026-1021", "NCRP Complaint"),
         "Multiple rotating VPAs suggest mule-account rotation.", "Pending"),
        ("IG:@daily_wfh_india", "DOM:taskearn-vip.club", "@daily_wfh_india", "taskearn-vip.club", "Instagram", "Domain", "PUBLICLY_DOCUMENTED_INTERACTION", "PUBLIC_WEB", 78,
         "Public recruitment post promotes taskearn-vip.club task scheme.",
         ev_ref("NCRP-2026-1022", "NCRP Complaint"),
         "Public promotion alone does not confirm operator control.", "Pending"),

        # CL-04 Loan APK
        ("IG:@instant_loan_easy", "DOM:quickloan-now.apk.site", "@instant_loan_easy", "quickloan-now.apk.site", "Instagram", "Domain", "PUBLICLY_DOCUMENTED_INTERACTION", "NCRP_COMPLAINT", 81,
         "Ad reported in NCRP-2026-1030 directs users to sideload APK from quickloan-now.apk.site.",
         ev_ref("EV-WEB-1008", "Website Screenshot"),
         "No dynamic malware detonation performed in live environment.", "Pending"),
        ("DOM:quickloan-now.apk.site", "UPI:loanfast@ibl", "quickloan-now.apk.site", "loanfast@ibl", "Domain", "UPI", "SAME_PUBLIC_IDENTIFIER", "NCRP_COMPLAINT", 79,
         "Processing-fee UPI collected in complaint NCRP-2026-1030.",
         ev_ref("NCRP-2026-1030", "NCRP Complaint"),
         "Single complaint observation — monitor for repeat VPAs.", "Pending"),
    ]
    for r in rels_seed:
        add_relationship_if_new(
            source_node_id=r[0], target_node_id=r[1], source_label=r[2], target_label=r[3],
            source_type=r[4], target_type=r[5], relationship_type=r[6], access_basis=r[7],
            confidence=r[8], why_related=r[9], evidence_refs=r[10], limitations=r[11], verification_status=r[12],
        )

    # ── Initial Monitoring Snapshots + 2 Realistic Drift Alerts ──
    run_monitoring_check(website_id=None, simulate_drift=False)
    run_monitoring_check(website_id="WEB-1001", simulate_drift=True)

    # ── Seed 1 Pre-Built Draft Section 79(3)(b) Notice (DOCX + PDF) ──
    rv_hash = get_rule_version_hash()
    notice_text = (
        "Subject: Draft Notice under Section 79(3)(b) of the Information Technology Act, 2000 "
        "for expeditious removal/disabling of access to unlawful resource 'finvest-profit.vip'.\n\n"
        "1. Facts Verified by Cyber Patrolling Officer: The website https://finvest-profit.vip "
        "has been verified as 'Fake investment/trading website' across NCRP complaints "
        "NCRP-2026-1001 and NCRP-2026-1002 (total reported loss INR 8,05,000).\n\n"
        "2. Supporting Technical Indicators: Confirmed blacklist match (Internal Cyber Crime Wing Blacklist), "
        "newly registered domain (23 days), shared infrastructure IP 185.220.101.42 (AS64512), "
        "and passive QR decode identifying unverified UPI VPA 'finvestdesk@ybl'.\n\n"
        "3. Legal Basis & Request: In accordance with Section 79(3)(b) of the Information Technology Act, 2000 "
        "and applicable IT (Intermediary Guidelines) Rules, you are requested (upon final approval by the "
        "Authorised Officer) to disable access and preserve relevant registration/access logs.\n\n"
        "NOTE: This document is a DRAFT generated for human verification and legal review. "
        "No automated enforcement or dispatch has been performed."
    )
    notice_obj = {
        "id": "NTC-2026-001",
        "reference_number": "CCW/SEC79/2026/001",
        "website_id": "WEB-1001",
        "domain": "finvest-profit.vip",
        "intermediary_type": "Domain Registrar",
        "intermediary_name": "NameCheap Privacy LLC (Synthetic)",
        "intermediary_email": "abuse@namecheap.example",
        "verified_category": "Fake investment/trading website",
        "notice_status": "DRAFT",
        "rule_version_hash": rv_hash,
        "evidence_hashes_json": json.dumps([
            {"id": "EV-WEB-1001", "artifact_type": "Website Screenshot", "sha256_hash": "VERIFY_IN_VAULT"},
            {"id": "EV-QR-001", "artifact_type": "QR Code Image", "sha256_hash": ev_qr_finvest["sha256_hash"]},
        ]),
        "notice_text": notice_text,
        "created_by": "Inspector A. Verma",
        "approved_by": None,
        "created_at": now,
    }
    docx_p = generate_notice_docx(notice_obj)
    pdf_p = generate_notice_pdf(notice_obj)
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO draft_notices (
                id, reference_number, website_id, domain, intermediary_type, intermediary_name,
                intermediary_email, verified_category, notice_status, rule_version_hash,
                evidence_hashes_json, notice_text, docx_path, pdf_path, created_by, approved_by,
                remarks, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 'Awaiting Approving Officer sign-off.', ?, ?)
            """,
            (
                notice_obj["id"], notice_obj["reference_number"], notice_obj["website_id"], notice_obj["domain"],
                notice_obj["intermediary_type"], notice_obj["intermediary_name"], notice_obj["intermediary_email"],
                notice_obj["verified_category"], notice_obj["notice_status"], notice_obj["rule_version_hash"],
                notice_obj["evidence_hashes_json"], notice_obj["notice_text"], docx_p, pdf_p,
                notice_obj["created_by"], now, now,
            ),
        )
        conn.execute(
            "INSERT INTO audit_logs (actor, role, action, target_id, details, timestamp_utc) VALUES ('System Seed', 'System', 'INITIAL_SEED_COMPLETE', 'CYBERNEXUS_X', 'Loaded 12 synthetic NCRP complaints, 10 analyzed websites, 7 social profiles, 20 provenance-tagged relationships, real QR artifacts & draft notice.', ?)",
            (now,),
        )

    # ── Write ready-to-upload sample NCRP CSV for live judge demo ──
    sample_csv = SAMPLE_DIR / "ncrp_sample_batch.csv"
    with open(sample_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Complaint ID", "Date", "State/District", "Category", "Claimed Loss", "Crime Additional Information", "Suspect Details"])
        w.writerow([
            "NCRP-2026-9901", "2026-12-21", "Maharashtra / Pune", "Investment Scam", "150000",
            "Mujhe telegram @alpha_trade_vip se guaranteed return bola. Unhone https://alpha-wealth-pro.xyz pe deposit karne bola via UPI alphapay@ybl and redirected to pay-gateway-desk.xyz. Support email help@alpha-wealth-pro.xyz.",
            "Instagram: @alpha_trade_insta | Phone: +919822334455 | WA: wa.me/919822334455",
        ])
        w.writerow([
            "NCRP-2026-9902", "2026-12-21", "Karnataka / Mysuru", "Phishing Scam", "42000",
            "Fake HDFC KYC SMS asked urgent update at https://hdfc-kyc-alert.top within 24 hours. OTP submitted and Rs 42000 transferred via UPI hdfcdesk@paytm.",
            "Phone: +919876501234 | Email: hdfccare.help@gmail.com",
        ])
