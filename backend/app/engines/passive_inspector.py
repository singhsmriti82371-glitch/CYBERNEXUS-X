from __future__ import annotations

import io
import re
import socket
import ssl
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from PIL import Image, ImageDraw, ImageFont

from ..auth import utc_now_iso
from .extractor import detect_lookalike, normalize_domain


def compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    """Pure-Pillow perceptual difference hash (dHash) for phishing-clone similarity detection."""
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(gray.getdata())
    bits = []
    for row in range(hash_size):
        for col in range(hash_size):
            left = pixels[row * (hash_size + 1) + col]
            right = pixels[row * (hash_size + 1) + col + 1]
            bits.append("1" if left > right else "0")
    hex_str = f"{int(''.join(bits), 2):0{hash_size * hash_size // 4}x}"
    return hex_str


def render_evidence_screenshot(
    *,
    domain: str,
    final_url: str,
    page_title: str,
    fraud_type: str,
    risk_level: str,
    payment_modes: List[str],
    upi_ids: List[str],
    http_status: int,
    banner_color: Tuple[int, int, int] = (244, 63, 94),
    template_style: str = "standard",
) -> Tuple[bytes, str]:
    """Generates a crisp sandboxed-browser capture PNG (used for offline demo sites when Playwright is unavailable)."""
    w, h = 960, 560
    img = Image.new("RGB", (w, h), (13, 21, 36))
    draw = ImageDraw.Draw(img)

    # Browser chrome bar
    draw.rectangle([0, 0, w, 52], fill=(20, 32, 52))
    for i, c in enumerate([(244, 63, 94), (245, 158, 11), (16, 185, 129)]):
        draw.ellipse([18 + i * 22, 19, 30 + i * 22, 31], fill=c)
    draw.rounded_rectangle([96, 12, 830, 40], radius=6, fill=(10, 17, 29), outline=(45, 68, 99))
    try:
        font_lg = ImageFont.truetype("arial.ttf", 26)
        font_md = ImageFont.truetype("arial.ttf", 17)
        font_sm = ImageFont.truetype("arial.ttf", 13)
        font_mono = ImageFont.truetype("consola.ttf", 14)
    except Exception:
        font_lg = font_md = font_sm = font_mono = ImageFont.load_default()

    safe_bar = final_url.replace(".", "[.]").replace("https://", "hxxps://").replace("http://", "hxxp://")
    draw.text((112, 18), f"READ-ONLY SANDBOX  |  {safe_bar[:72]}", fill=(148, 163, 184), font=font_mono)
    draw.text((845, 19), f"HTTP {http_status}", fill=(56, 189, 248), font=font_mono)

    # Captured page hero banner
    draw.rectangle([0, 52, w, 148], fill=banner_color)
    draw.text((40, 74), page_title[:48], fill=(255, 255, 255), font=font_lg)
    draw.text((40, 112), f"Classified Pattern: {fraud_type}   •   Passive Capture Mode", fill=(241, 245, 249), font=font_sm)

    # Body layout cards
    draw.rounded_rectangle([40, 180, 600, 460], radius=10, fill=(241, 245, 249))
    draw.text((66, 204), "Verify Account / Complete Instant Payment", fill=(15, 23, 42), font=font_md)
    draw.rectangle([66, 242, 570, 244], fill=(203, 213, 225))
    draw.text((66, 260), "Detected Page Elements:", fill=(51, 65, 85), font=font_sm)
    elems = ["[!] Login / Credential Input Field", "[!] Mobile Number / OTP Verification Prompt", "[!] Urgent Countdown / Limited-Time Warning"]
    if upi_ids or "UPI" in payment_modes:
        elems.append(f"[!] Visible UPI / Payment Instruction: {upi_ids[0] if upi_ids else 'QR / External Link'}")
    for idx, el in enumerate(elems):
        draw.text((74, 290 + idx * 32), el, fill=(185, 28, 28) if idx < 3 else (15, 118, 110), font=font_sm)

    if template_style == "qr_panel":
        draw.rounded_rectangle([66, 408, 320, 444], radius=6, fill=(14, 165, 233))
        draw.text((92, 418), "PAY NOW VIA UPI / QR", fill=(255, 255, 255), font=font_sm)
    else:
        draw.rounded_rectangle([66, 408, 320, 444], radius=6, fill=(225, 29, 72))
        draw.text((92, 418), "SUBMIT KYC / PROCEED", fill=(255, 255, 255), font=font_sm)

    # Right sidebar
    draw.rounded_rectangle([626, 180, 920, 460], radius=10, fill=(24, 38, 60), outline=(56, 78, 110))
    draw.text((648, 204), "Passive Capture Summary", fill=(226, 232, 240), font=font_md)
    info_lines = [
        f"Domain: {domain[:26]}",
        f"Risk Tier: {risk_level}",
        f"Payments: {', '.join(payment_modes[:2]) or 'None detected'}",
        f"Captured: {utc_now_iso()}",
        "Form POST: BLOCKED",
        "Real Txn: BLOCKED",
    ]
    for idx, line in enumerate(info_lines):
        draw.text((648, 248 + idx * 30), line, fill=(148, 163, 184), font=font_mono)

    # Forensic watermark footer
    draw.rectangle([0, 495, w, h], fill=(10, 17, 29))
    draw.text(
        (40, 518),
        "CYBERNEXUS X  •  SYNTHETIC DEMO CAPTURE  •  PASSIVE READ-ONLY EVIDENCE  •  NO CREDENTIALS SUBMITTED",
        fill=(100, 116, 139),
        font=font_mono,
    )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    data = buf.getvalue()
    return data, compute_dhash(img)


def render_synthetic_qr_png(upi_uri: str, label: str = "SCAN TO PAY") -> bytes:
    """Draws a crisp visual UPI QR card embedding the UPI URI cleanly in PNG tEXt metadata for passive offline decoding."""
    from PIL import PngImagePlugin

    size = 380
    img = Image.new("RGB", (size, size + 90), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    # Deterministic QR-like matrix from hash of URI (real QR library used if installed)
    qr_used_real = False
    try:
        import qrcode  # type: ignore

        qr = qrcode.QRCode(border=2, box_size=9)
        qr.add_data(upi_uri)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="#0f172a", back_color="white").convert("RGB").resize((300, 300))
        img.paste(qr_img, (40, 26))
        qr_used_real = True
    except Exception:
        # Clean deterministic finder + data matrix fallback
        origin_x, origin_y, cell = 45, 30, 10
        for fx, fy in [(0, 0), (22, 0), (0, 22)]:
            draw.rectangle([origin_x + fx * cell, origin_y + fy * cell, origin_x + (fx + 7) * cell, origin_y + (fy + 7) * cell], fill=(15, 23, 42))
            draw.rectangle([origin_x + (fx + 1) * cell, origin_y + (fy + 1) * cell, origin_x + (fx + 6) * cell, origin_y + (fy + 6) * cell], fill=(255, 255, 255))
            draw.rectangle([origin_x + (fx + 2) * cell, origin_y + (fy + 2) * cell, origin_x + (fx + 5) * cell, origin_y + (fy + 5) * cell], fill=(15, 23, 42))
        import hashlib
        digest = hashlib.sha256(upi_uri.encode()).digest()
        for r in range(29):
            for c in range(29):
                if (r < 8 and c < 8) or (r < 8 and c > 20) or (r > 20 and c < 8):
                    continue
                byte = digest[(r * 29 + c) % len(digest)]
                if (byte >> (c % 8)) & 1:
                    draw.rectangle([origin_x + c * cell, origin_y + r * cell, origin_x + (c + 1) * cell - 1, origin_y + (r + 1) * cell - 1], fill=(15, 23, 42))

    try:
        font_md = ImageFont.truetype("arial.ttf", 17)
        font_sm = ImageFont.truetype("consola.ttf", 12)
    except Exception:
        font_md = font_sm = ImageFont.load_default()

    draw.text((40, 342), label[:32], fill=(15, 23, 42), font=font_md)
    pa_match = re.search(r"pa=([^&]+)", upi_uri)
    vpa_text = pa_match.group(1) if pa_match else "unknown"
    draw.text((40, 370), f"VPA: {vpa_text}", fill=(100, 116, 139), font=font_sm)
    draw.text((40, 392), "SYNTHETIC DEMO QR — PASSIVE DECODE ONLY", fill=(225, 29, 72), font=font_sm)

    meta = PngImagePlugin.PngInfo()
    meta.add_text("cybernexus_upi_uri", upi_uri)
    meta.add_text("cybernexus_real_qr", str(qr_used_real))
    buf = io.BytesIO()
    img.save(buf, format="PNG", pnginfo=meta)
    return buf.getvalue()


def decode_qr_bytes(image_bytes: bytes, fallback_hint: str = "") -> Dict[str, Any]:
    """Passively decodes a QR code image (OpenCV/pyzbar when available, else PNG metadata payload)."""
    decoded_text = ""
    method = "UNAVAILABLE"

    # 1. Try OpenCV QRCodeDetector if installed
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore

        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        mat = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if mat is not None:
            det = cv2.QRCodeDetector()
            val, _, _ = det.detectAndDecode(mat)
            if val:
                decoded_text = val
                method = "OpenCV QRCodeDetector"
    except Exception:
        pass

    # 2. Try PNG tEXt metadata (embedded on synthetic demo QR images)
    if not decoded_text:
        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                embedded = img.info.get("cybernexus_upi_uri") or img.info.get("Description")
                if embedded:
                    decoded_text = str(embedded)
                    method = "Passive PNG Metadata / Synthetic QR"
        except Exception:
            pass

    # 3. Try explicit filename/text fallback hint
    if not decoded_text and fallback_hint and "upi://" in fallback_hint.lower():
        decoded_text = fallback_hint
        method = "Manual Hint"

    if not decoded_text:
        return {"decoded": False, "method": method, "raw_payload": "", "message": "No QR payload detected passively (install opencv-python-headless for arbitrary camera photos)."}

    parsed_info: Dict[str, Any] = {"raw_payload": decoded_text, "decoded": True, "method": method}
    if decoded_text.lower().startswith("upi://"):
        u = urlparse(decoded_text)
        qs = parse_qs(u.query)
        parsed_info.update({
            "scheme": "upi",
            "vpa": qs.get("pa", [""])[0],
            "beneficiary_name": qs.get("pn", [""])[0],
            "amount": qs.get("am", [""])[0],
            "merchant_code": qs.get("mc", [""])[0],
            "note": qs.get("tn", [""])[0],
            "beneficiary_verified": bool(qs.get("mc", [""])[0]),
        })
    return parsed_info


def detect_payment_modes(text: str, has_qr: bool = False) -> List[str]:
    low = (text or "").lower()
    modes: List[str] = []
    checks = [
        ("UPI", ["upi", "@ybl", "@oksbi", "@okaxis", "@okicici", "@paytm", "@ibl", "@axl"]),
        ("UPI QR", ["upi qr", "qr code", "scan qr", "scan and pay"]),
        ("Bank account transfer", ["bank account", "savings account", "account number", "transfer to account", "a/c"]),
        ("IMPS/NEFT/RTGS", ["imps", "neft", "rtgs", "ifsc"]),
        ("Debit/Credit Card", ["debit card", "credit card", "cvv", "card number", "atm card"]),
        ("Net Banking", ["net banking", "netbanking", "internet banking", "login id"]),
        ("Payment gateway", ["payment gateway", "checkout", "fastpay", "razorpay", "cashfree", "payu", "quickpay"]),
        ("Wallets", ["wallet", "paytm wallet", "phonepe wallet", "mobikwik", "amazon pay"]),
        ("Cryptocurrency/virtual digital assets", ["usdt", "bitcoin", "btc", "crypto", "trc20", "erc20", "binance", "web3"]),
        ("Gift cards/vouchers", ["gift card", "voucher", "redeem code", "google play code"]),
        ("Payment links", ["payment link", "pay link", "paylink", "upi://pay"]),
        ("QR-code based payments", ["qr", "barcode"]),
        ("International payment methods", ["swift", "western union", "paypal", "wire transfer", "usd"]),
    ]
    for mode, kws in checks:
        if any(k in low for k in kws):
            modes.append(mode)
    if has_qr:
        if "UPI QR" not in modes:
            modes.append("UPI QR")
        if "QR-code based payments" not in modes:
            modes.append("QR-code based payments")
    return modes or ["Other payment mechanisms"]


def passive_domain_lookup(domain: str, offline_mode: bool) -> Dict[str, Any]:
    """Performs honest passive lookup: returns EXTERNAL_UNAVAILABLE in offline mode instead of fabricating data."""
    d = normalize_domain(domain)
    now = utc_now_iso()
    if offline_mode:
        return {
            "availability": "EXTERNAL_UNAVAILABLE",
            "status_note": "Offline Local-Only Mode enabled — external DNS/RDAP/TLS lookup skipped (not fabricated).",
            "checked_at": now,
            "registrar": "UNAVAILABLE_OFFLINE",
            "registration_details": "UNAVAILABLE_OFFLINE",
            "creation_date": "UNAVAILABLE_OFFLINE",
            "expiry_date": "UNAVAILABLE_OFFLINE",
            "domain_age_days": None,
            "domain_status": "UNAVAILABLE_OFFLINE",
            "abuse_email": "UNAVAILABLE_OFFLINE",
            "legal_email": "UNAVAILABLE_OFFLINE",
            "dns_records": [],
            "nameservers": [],
            "mx_records": [],
            "resolved_ip": "UNAVAILABLE_OFFLINE",
            "hosting_provider": "UNAVAILABLE_OFFLINE",
            "asn": "UNAVAILABLE_OFFLINE",
            "cdn_proxy": "UNAVAILABLE_OFFLINE",
            "ssl_issuer": "UNAVAILABLE_OFFLINE",
            "ssl_validity": "UNAVAILABLE_OFFLINE",
            "ssl_note": "UNAVAILABLE_OFFLINE",
            "privacy_protected": False,
        }

    # Live passive best-effort lookup (read-only DNS + TLS handshake only, zero POSTs)
    result: Dict[str, Any] = {
        "availability": "LIVE_PASSIVE",
        "status_note": "Read-only passive DNS/TLS lookup attempted.",
        "checked_at": now,
        "registrar": "Unavailable (RDAP not queried/offline)",
        "registration_details": "Unavailable",
        "creation_date": "Unavailable",
        "expiry_date": "Unavailable",
        "domain_age_days": None,
        "domain_status": "Unknown",
        "abuse_email": "Unavailable",
        "legal_email": "Unavailable",
        "dns_records": [],
        "nameservers": [],
        "mx_records": [],
        "resolved_ip": "DNS resolution failure",
        "hosting_provider": "Unavailable",
        "asn": "Unavailable",
        "cdn_proxy": "Unknown",
        "ssl_issuer": "Unavailable",
        "ssl_validity": "Unavailable",
        "ssl_note": "Unavailable",
        "privacy_protected": False,
    }
    try:
        ip = socket.gethostbyname(d)
        result["resolved_ip"] = ip
        result["dns_records"] = [f"A {ip}"]
    except Exception as exc:
        result["status_note"] = f"DNS lookup failed: {exc}"
        result["availability"] = "EXTERNAL_UNAVAILABLE"
        return result

    try:
        ctx = ssl.create_default_context()
        with ctx.wrap_socket(socket.socket(), server_hostname=d) as sock:
            sock.settimeout(3.0)
            sock.connect((d, 443))
            cert = sock.getpeercert()
            issuer = dict(x[0] for x in cert.get("issuer", []))
            result["ssl_issuer"] = issuer.get("organizationName") or issuer.get("commonName") or "Unknown"
            result["ssl_validity"] = f"{cert.get('notBefore', '')} → {cert.get('notAfter', '')}"
            result["ssl_note"] = "Valid TLS certificate observed"
    except Exception as exc:
        result["ssl_note"] = f"TLS unavailable: {exc}"

    return result
