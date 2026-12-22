from __future__ import annotations

import re
from typing import Any, Dict, List, Set, Tuple
from urllib.parse import urlparse

# ── Protected Brand Reference List for Look-Alike / Homoglyph Detection ───
PROTECTED_BRANDS = {
    "sbi": ["sbi.co.in", "onlinesbi.sbi"],
    "hdfc": ["hdfcbank.com"],
    "icici": ["icicibank.com"],
    "paytm": ["paytm.com"],
    "phonepe": ["phonepe.com"],
    "gpay": ["pay.google.com"],
    "amazon": ["amazon.in", "amazon.com"],
    "flipkart": ["flipkart.com"],
    "gov": ["india.gov.in", "incometax.gov.in", "epfindia.gov.in", "parivahan.gov.in"],
    "zerodha": ["zerodha.com"],
    "groww": ["groww.in"],
    "indiapost": ["indiapost.gov.in"],
    "npci": ["npci.org.in"],
    "airtel": ["airtel.in"],
    "jio": ["jio.com"],
}

HOMOGLYPH_MAP = {
    "0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "8": "b",
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "і": "i", "х": "x",  # Cyrillic
}

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
UPI_RE = re.compile(r"\b([a-zA-Z0-9._\-]{3,64}@(?:upi|ybl|oksbi|okaxis|okicici|okhdfcbank|paytm|ibl|axl|apl|fbl|kotak|sbi|icici|hdfc|barodampay|pnb|postbank|airtel|jio|waicici|waaxis))\b", re.I)
UPI_URI_RE = re.compile(r"upi://pay\?[^\s\"'<>]+", re.I)
URL_RE = re.compile(r"(https?://[^\s,;\"'<>]+|www\.[^\s,;\"'<>]+|\b(?:t\.me|wa\.me|bit\.ly|tinyurl\.com|cutt\.ly)/[^\s,;\"'<>]+)", re.I)
DOMAIN_RE = re.compile(r"\b([a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9\-]+)*\.(?:in|com|co\.in|org|net|xyz|top|shop|site|online|vip|club|cc|info|app|link|click|loan|bet|apk|pro|live|buzz|store|support|help|me|io))\b", re.I)
IG_RE = re.compile(r"(?:instagram\.com/([A-Za-z0-9._]{3,30})|(?:instagram|insta|ig)\s*(?:id|handle|profile|account|page)?\s*[:\-]?\s*@?([A-Za-z0-9._]{3,30}))", re.I)
TG_RE = re.compile(r"(?:t\.me/(?:\+)?([A-Za-z0-9_]{4,35})|(?:telegram|tg)\s*(?:id|channel|group|handle|bot)?\s*[:\-]?\s*@([A-Za-z0-9_]{4,35}))", re.I)
FB_RE = re.compile(r"(?:facebook\.com/(?:profile\.php\?id=\d+|[A-Za-z0-9.\-_]{3,50})|(?:facebook|fb)\s*(?:page|profile|id)?\s*[:\-]\s*([A-Za-z0-9.\-_]{3,40}))", re.I)
WA_RE = re.compile(r"(?:wa\.me/(\+?\d{10,13})|(?:whatsapp|wa)\s*(?:no|number|num|group|link)?\s*[:\-]?\s*(\+?91[\s\-]?[6-9]\d{9}|[6-9]\d{9}))", re.I)
PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s\-]?|91[\s\-]?|0)?([6-9]\d{9})(?!\d)")
AT_HANDLE_RE = re.compile(r"(?<![A-Za-z0-9._%+\-])@([A-Za-z][A-Za-z0-9._]{3,30})")
CRYPTO_RE = re.compile(r"\b(T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40}|bc1[a-zA-HJ-NP-Z0-9]{25,59})\b")
IFSC_RE = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")
AMOUNT_RE = re.compile(r"(?:rs\.?|inr|₹|rupees?)\s*([0-9][0-9,]*(?:\.\d{1,2})?)|([0-9][0-9,]{2,})\s*(?:rs|inr|rupees?|kat gaye|transferred|debited|paid|loss)", re.I)

NON_HANDLE_WORDS = {
    "gmail", "yahoo", "outlook", "hotmail", "proton", "example", "email", "mail",
    "upi", "ybl", "oksbi", "okaxis", "okicici", "okhdfcbank", "paytm", "ibl", "axl",
    "gmail.com", "yahoo.com", "support", "contact", "admin", "info", "help", "com",
    "the", "and", "for", "with", "from", "this", "that", "account", "number", "link",
    "page", "group", "channel", "profile", "official", "india", "fake", "scam",
}


def defang_url(value: str) -> str:
    return (
        value.replace("https://", "hxxps://")
        .replace("http://", "hxxp://")
        .replace(".", "[.]")
    )


def normalize_domain(raw: str) -> str:
    v = raw.strip().lower()
    if "://" in v:
        parsed = urlparse(v)
        v = parsed.netloc or parsed.path
    elif v.startswith("www."):
        v = v.split("/", 1)[0]
    else:
        v = v.split("/", 1)[0]
    v = v.split(":", 1)[0]
    if v.startswith("www."):
        v = v[4:]
    return v.strip(".,;:)'\"<>")


def normalize_url(raw: str) -> str:
    v = raw.strip().rstrip(".,;:)'\"<>")
    if v.lower().startswith("www.") or v.lower().startswith(("t.me/", "wa.me/", "bit.ly/", "tinyurl.com/", "cutt.ly/")):
        v = "https://" + v
    parsed = urlparse(v)
    if not parsed.scheme:
        v = "https://" + v
        parsed = urlparse(v)
    # strip tracking query params
    if parsed.query:
        clean_parts = [p for p in parsed.query.split("&") if not p.lower().startswith(("utm_", "fbclid", "gclid"))]
        query = "&".join(clean_parts)
        return parsed._replace(query=query).geturl()
    return v


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[j - 1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def detect_lookalike(domain: str) -> Dict[str, Any]:
    d = normalize_domain(domain)
    if not d:
        return {"is_lookalike": False}
    sld = d.split(".", 1)[0]
    has_non_ascii = any(ord(ch) > 127 for ch in d)
    skeleton = "".join(HOMOGLYPH_MAP.get(ch, ch) for ch in sld)
    suspicious_tld = d.endswith((".xyz", ".top", ".shop", ".vip", ".club", ".click", ".buzz", ".loan", ".site", ".online", ".store", ".bet"))

    hits: List[Dict[str, Any]] = []
    for brand, official_domains in PROTECTED_BRANDS.items():
        if d in official_domains:
            return {"is_lookalike": False, "official_match": True, "brand": brand}
        if brand in skeleton and d not in official_domains:
            reason = "Homoglyph + brand impersonation" if (skeleton != sld or has_non_ascii) else "Brand keyword in non-official domain"
            if suspicious_tld:
                reason += " + high-risk TLD"
            hits.append({
                "brand": brand,
                "official": official_domains[0],
                "edit_distance": _levenshtein(skeleton, brand),
                "has_homoglyphs": skeleton != sld or has_non_ascii,
                "suspicious_tld": suspicious_tld,
                "reason": reason,
            })
        elif abs(len(skeleton) - len(brand)) <= 2 and len(brand) >= 4:
            dist = _levenshtein(skeleton, brand)
            if 1 <= dist <= 2:
                hits.append({
                    "brand": brand,
                    "official": official_domains[0],
                    "edit_distance": dist,
                    "has_homoglyphs": skeleton != sld or has_non_ascii,
                    "suspicious_tld": suspicious_tld,
                    "reason": f"Typosquatting variation (edit distance {dist} from '{brand}')",
                })

    if hits:
        best = sorted(hits, key=lambda h: (h["edit_distance"], not h["has_homoglyphs"]))[0]
        return {"is_lookalike": True, **best}
    return {"is_lookalike": False, "suspicious_tld": suspicious_tld, "has_homoglyphs": has_non_ascii}


def _snippet(text: str, needle: str, width: int = 55) -> str:
    idx = text.lower().find(needle.lower())
    if idx == -1:
        return text[:110]
    start = max(0, idx - width)
    end = min(len(text), idx + len(needle) + width)
    return ("..." if start > 0 else "") + text[start:end].strip() + ("..." if end < len(text) else "")


def extract_indicators(crime_info: str, suspect_details: str = "") -> List[Dict[str, Any]]:
    """Multi-method extraction (regex + Hinglish/English pattern cues + normalization)."""
    found: List[Dict[str, Any]] = []
    seen: Set[Tuple[str, str]] = set()

    def add(ind_type: str, value: str, source_field: str, source_text: str, canonical: str = "") -> None:
        val = value.strip().strip(".,;:)'\"<>")
        if not val or len(val) < 3:
            return
        canon = (canonical or val).lower().strip()
        key = (ind_type, canon)
        if key in seen:
            return
        seen.add(key)
        defanged = defang_url(val) if ind_type in ("URL", "Domain", "PaymentLink") else val
        found.append({
            "type": ind_type,
            "value": val,
            "canonical_value": canon,
            "defanged_value": defanged,
            "source_field": source_field,
            "snippet": _snippet(source_text, val),
        })

    for field_name, text in [("crime_additional_info", crime_info or ""), ("suspect_details", suspect_details or "")]:
        if not text.strip():
            continue

        # 1. UPI URIs
        for m in UPI_URI_RE.findall(text):
            add("PaymentLink", m, field_name, text, m.lower())
            pa = re.search(r"pa=([^&\s]+)", m, re.I)
            if pa:
                add("UPI", pa.group(1), field_name, text, pa.group(1).lower())

        # 2. Explicit UPI VPAs
        upi_set: Set[str] = set()
        for m in UPI_RE.findall(text):
            upi_set.add(m.lower())
            add("UPI", m, field_name, text, m.lower())

        # 3. Emails (skip UPI VPAs already matched)
        for m in EMAIL_RE.findall(text):
            if m.lower() not in upi_set:
                add("Email", m, field_name, text, m.lower())

        # 4. URLs (classify social & payment links separately too)
        for raw_url in URL_RE.findall(text):
            norm = normalize_url(raw_url)
            dom = normalize_domain(norm)
            low = norm.lower()
            if "instagram.com/" in low:
                handle = low.split("instagram.com/", 1)[1].split("/", 1)[0].split("?", 1)[0]
                if handle and handle not in ("p", "reel", "stories", "explore"):
                    add("Instagram", f"@{handle.lstrip('@')}", field_name, text, handle.lstrip("@"))
            elif "t.me/" in low:
                handle = low.split("t.me/", 1)[1].split("/", 1)[0].split("?", 1)[0]
                add("Telegram", f"@{handle.lstrip('+@')}", field_name, text, handle.lstrip("+@"))
            elif "wa.me/" in low:
                num = re.sub(r"\D", "", low.split("wa.me/", 1)[1])
                if len(num) >= 10:
                    add("WhatsApp", f"+{num}" if num.startswith("91") else f"+91{num[-10:]}", field_name, text, f"+91{num[-10:]}")
            elif "facebook.com/" in low:
                add("Facebook", norm, field_name, text, dom + "/" + low.split("facebook.com/", 1)[1].split("?", 1)[0])
            else:
                add("URL", norm, field_name, text, norm.lower())
                if dom and dom not in ("bit.ly", "tinyurl.com", "cutt.ly"):
                    add("Domain", dom, field_name, text, dom)

        # 5. Bare domains
        for dom in DOMAIN_RE.findall(text):
            nd = normalize_domain(dom)
            if nd in ("gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "t.me", "wa.me", "instagram.com", "facebook.com", "bit.ly", "tinyurl.com"):
                continue
            # Avoid matching email domain parts if prefixed with @
            if f"@{nd}" in text.lower():
                continue
            add("Domain", nd, field_name, text, nd)

        # 6. Instagram handles
        for g1, g2 in IG_RE.findall(text):
            h = (g1 or g2).strip("@.").lower()
            if h and h not in NON_HANDLE_WORDS and not h.isdigit() and len(h) >= 3:
                add("Instagram", f"@{h}", field_name, text, h)

        # 7. Telegram handles
        for g1, g2 in TG_RE.findall(text):
            h = (g1 or g2).strip("@.").lower()
            if h and h not in NON_HANDLE_WORDS and len(h) >= 4:
                add("Telegram", f"@{h}", field_name, text, h)

        # 8. Facebook pages/profiles
        for m in FB_RE.finditer(text):
            raw = m.group(1) or m.group(0)
            if "facebook.com" in raw.lower():
                add("Facebook", normalize_url(raw), field_name, text, raw.lower())
            elif raw and raw.lower() not in NON_HANDLE_WORDS:
                add("Facebook", raw, field_name, text, raw.lower())

        # 9. WhatsApp numbers
        for g1, g2 in WA_RE.findall(text):
            digits = re.sub(r"\D", "", g1 or g2)
            if len(digits) >= 10:
                norm_p = f"+91{digits[-10:]}"
                add("WhatsApp", norm_p, field_name, text, norm_p)

        # 10. Phone numbers
        for num in PHONE_RE.findall(text):
            if len(num) == 10:
                norm_p = f"+91{num}"
                add("Phone", norm_p, field_name, text, norm_p)

        # 11. Crypto wallets & IFSC
        for w in CRYPTO_RE.findall(text):
            add("CryptoWallet", w, field_name, text, w.lower())
        for code in IFSC_RE.findall(text):
            add("BankIFSC", code, field_name, text, code.upper())

    return found


def estimate_loss_amount(text: str) -> float:
    m = AMOUNT_RE.search(text or "")
    if not m:
        return 0.0
    val = (m.group(1) or m.group(2) or "0").replace(",", "")
    try:
        return float(val)
    except Exception:
        return 0.0


def classify_fraud_narrative(crime_info: str, suspect_details: str = "") -> Tuple[str, str, float, str]:
    """Deterministic + Hinglish-aware contextual classifier (augmented by Ollama if available)."""
    combined = f"{crime_info} {suspect_details}".lower()
    checks = [
        (["trading", "investment", "stock", "ipo", "profit", "double", "return", "demat", "portfolio", "munafa", "invest"], "Fake investment/trading website", "Investment / Trading Fraud", 0.89),
        (["job", "task", "part time", "part-time", "work from home", "wfh", "rating", "review", "prepaid task", "telegram task", "salary", "naukri"], "Fake job/recruitment website", "Part-Time Job / Task Scam", 0.88),
        (["loan", "instant loan", "credit", "emi", "processing fee", "noc", "cibil", "apk", "karz"], "Fake loan website", "Instant Loan / APK Fraud", 0.86),
        (["customer care", "helpline", "toll free", "refund", "support", "complaint number", "courier", "parcel", "indiapost", "kyc update"], "Fake customer-care/support website", "Customer-Care / Impersonation Scam", 0.87),
        (["kyc", "otp", "pan update", "bank block", "account suspend", "netbanking", "login", "sbi", "hdfc", "icici", "password", "kat gaye"], "Fake banking/financial website", "Banking / KYC Phishing", 0.90),
        (["crypto", "usdt", "bitcoin", "btc", "trc20", "binance", "web3", "nft", "airdrop"], "Cryptocurrency/virtual-asset scam website", "Cryptocurrency Scam", 0.88),
        (["gov", "challan", "pm ", "subsidy", "ration", "epfo", "income tax", "parivahan", "e-challan", "police", "digital arrest"], "Fake government website", "Government Impersonation Fraud", 0.86),
        (["betting", "gambling", "casino", "aviator", "color prediction", "colour prediction", "satta", "rummy"], "Gambling/betting-related website", "Illegal Betting / Gambling Fraud", 0.85),
        (["shopping", "order", "iphone", "sale", "discount", "offer", "store", "delivery", "cod", "ecommerce"], "Fake e-commerce/shopping website", "Fake E-Commerce Scam", 0.84),
        (["instagram", "verify badge", "blue tick", "login page", "followers", "copyright", "account disabled"], "Fake social-media/login page", "Social Media Account Phishing", 0.83),
        (["apk", "download app", "remote app", "anydesk", "teamviewer", "screen share", "malware"], "Malware/malicious download website", "Malware / Remote-Access Fraud", 0.85),
        (["payment", "upi", "qr", "gateway", "fastpay", "gift card", "voucher", "checkout"], "Fraudulent payment website", "Payment Gateway / UPI Fraud", 0.80),
    ]

    best_hits = 0
    best = ("Suspicious website – category undetermined", "Other cyber-fraud", 0.52, "No strong keyword cluster matched; requires analyst review.")
    for kws, site_type, fraud_type, base_conf in checks:
        matched = [k for k in kws if k in combined]
        if len(matched) > best_hits:
            best_hits = len(matched)
            conf = min(0.95, base_conf + 0.02 * max(0, len(matched) - 2))
            rationale = f"Matched {len(matched)} contextual indicator(s) in narrative: {', '.join(matched[:5])}."
            best = (site_type, fraud_type, round(conf, 2), rationale)

    return best


def summarize_narrative(crime_info: str, fraud_type: str, indicators: List[Dict[str, Any]], loss: float) -> str:
    ind_types: Dict[str, int] = {}
    for ind in indicators:
        ind_types[ind["type"]] = ind_types.get(ind["type"], 0) + 1
    parts = [f"{cnt} {t}" for t, cnt in sorted(ind_types.items())]
    loss_str = f" Claimed loss: ₹{loss:,.0f}." if loss > 0 else ""
    ind_str = f" Extracted indicators: {', '.join(parts)}." if parts else " No digital indicators extracted."
    return f"Suspected {fraud_type}.{loss_str}{ind_str} Narrative excerpt: {crime_info.strip()[:140]}"
