from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional

from ..auth import utc_now_iso
from ..database import get_db, rows_to_dicts, safe_json_loads
from ..schemas import MONITORING_CHANGE_TYPES

# Maps snapshot field -> exact requirement doc change type & severity
DRIFT_FIELD_MAP = [
    ("resolved_ip", "IP changes", "High"),
    ("dns_summary", "DNS changes", "Medium"),
    ("hosting_provider", "Hosting changes", "High"),
    ("registrar", "Registrar changes", "Medium"),
    ("ssl_issuer", "SSL certificate changes", "Medium"),
    ("content_fingerprint", "Website content changes", "High"),
    ("payment_gateway", "Payment gateway changes", "Critical"),
    ("upi_summary", "Payment identifier changes", "Critical"),
    ("related_domains", "Newly identified related domains", "High"),
    ("blacklist_status", "Blacklist status changes", "Critical"),
    ("availability", "Website availability/status changes", "Medium"),
]


def _build_snapshot_dict(w: Dict[str, Any]) -> Dict[str, Any]:
    intel = safe_json_loads(w.get("domain_intel_json"), {})
    pay_det = safe_json_loads(w.get("payment_details_json"), {})
    return {
        "resolved_ip": str(intel.get("resolved_ip", "UNAVAILABLE_OFFLINE")),
        "dns_summary": ", ".join(intel.get("nameservers", [])[:3]) or "UNAVAILABLE_OFFLINE",
        "hosting_provider": str(intel.get("hosting_provider", "UNAVAILABLE_OFFLINE")),
        "registrar": str(intel.get("registrar", "UNAVAILABLE_OFFLINE")),
        "ssl_issuer": str(intel.get("ssl_issuer", "UNAVAILABLE_OFFLINE")),
        "content_fingerprint": str(w.get("page_title", ""))[:40] + f" (HTTP {w.get('http_status')})",
        "payment_gateway": str(pay_det.get("gateway_name") or "Not Identified"),
        "upi_summary": ", ".join(pay_det.get("upi_ids", [])[:3]) or "None",
        "related_domains": str(pay_det.get("gateway_domain") or "None"),
        "blacklist_status": str(w.get("blacklist_status", "Unknown")),
        "availability": str(w.get("access_status", "Accessible")),
    }


def run_monitoring_check(website_id: Optional[str] = None, simulate_drift: bool = False) -> Dict[str, Any]:
    now = utc_now_iso()
    alerts_created: List[Dict[str, Any]] = []
    checked = 0

    with get_db() as conn:
        if website_id:
            targets = rows_to_dicts(conn.execute("SELECT * FROM websites WHERE id = ?", (website_id,)).fetchall())
        else:
            targets = rows_to_dicts(conn.execute("SELECT * FROM websites LIMIT 8").fetchall())

        for idx, w in enumerate(targets):
            checked += 1
            curr = _build_snapshot_dict(w)
            prev_row = conn.execute(
                "SELECT snapshot_json FROM monitoring_snapshots WHERE website_id = ? ORDER BY captured_at DESC LIMIT 1",
                (w["id"],),
            ).fetchone()
            prev = safe_json_loads(prev_row["snapshot_json"], curr) if prev_row else None

            # Optional explicit drift simulation for hackathon demo showcasing 11-type alerts
            if simulate_drift and idx == 0:
                curr = dict(curr)
                curr["resolved_ip"] = "185.220.101." + str(40 + (hash(now) % 90))
                curr["upi_summary"] = "rotated.paydesk" + str(hash(now) % 99) + "@ybl"
                curr["blacklist_status"] = "Confirmed Blacklisted"
                curr["content_fingerprint"] = curr["content_fingerprint"] + " [Updated DOM]"

            drift_hits: List[Dict[str, Any]] = []
            if prev:
                for key, change_type, severity in DRIFT_FIELD_MAP:
                    if str(prev.get(key, "")) != str(curr.get(key, "")):
                        aid = f"ALT-{uuid.uuid4().hex[:8].upper()}"
                        summary = f"{change_type} detected on {w['domain']}: '{prev.get(key)}' → '{curr.get(key)}'"
                        conn.execute(
                            """
                            INSERT INTO change_alerts (
                                id, website_id, domain, change_type, severity,
                                previous_value, new_value, summary, acknowledged, detected_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                            """,
                            (aid, w["id"], w["domain"], change_type, severity, str(prev.get(key)), str(curr.get(key)), summary, now),
                        )
                        hit = {"id": aid, "domain": w["domain"], "change_type": change_type, "severity": severity, "summary": summary}
                        drift_hits.append(hit)
                        alerts_created.append(hit)

            snap_id = f"SNP-{uuid.uuid4().hex[:8].upper()}"
            conn.execute(
                """
                INSERT INTO monitoring_snapshots (id, website_id, domain, snapshot_json, drift_detected, captured_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (snap_id, w["id"], w["domain"], json.dumps(curr), 1 if drift_hits else 0, now),
            )

    return {
        "checked_domains": checked,
        "new_alerts": len(alerts_created),
        "alerts": alerts_created,
        "change_types_supported": MONITORING_CHANGE_TYPES,
        "checked_at": now,
    }


def list_alerts_and_snapshots() -> Dict[str, Any]:
    with get_db() as conn:
        alerts = rows_to_dicts(conn.execute("SELECT * FROM change_alerts ORDER BY detected_at DESC").fetchall())
        snaps = rows_to_dicts(conn.execute("SELECT * FROM monitoring_snapshots ORDER BY captured_at DESC LIMIT 60").fetchall())
        for s in snaps:
            s["snapshot"] = safe_json_loads(s.pop("snapshot_json", "{}"), {})
        return {"alerts": alerts, "snapshots": snaps, "supported_change_types": MONITORING_CHANGE_TYPES}
