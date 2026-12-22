from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional

from ..auth import log_audit, utc_now_iso
from ..config import OLLAMA_MODEL, OLLAMA_URL
from ..database import get_db, get_setting, rows_to_dicts, safe_json_loads
from .correlation import add_relationship_if_new
from .evidence_vault import store_evidence
from .extractor import (
    classify_fraud_narrative,
    detect_lookalike,
    estimate_loss_amount,
    extract_indicators,
    normalize_domain,
    summarize_narrative,
)
from .passive_inspector import (
    detect_payment_modes,
    passive_domain_lookup,
    render_evidence_screenshot,
)
from .scoring import evaluate_payment_risk, evaluate_website_risk

AGENT_SPECS = [
    {"id": "A1", "name": "Complaint Agent", "allowed_tools": ["pandas_parser", "ollama_local_llm", "db_read"], "denied": ["external_network", "final_labeling"]},
    {"id": "A2", "name": "Extraction Agent", "allowed_tools": ["regex_extractor", "spacy_ner", "url_normalizer", "homoglyph_detector"], "denied": ["modify_raw_complaint"]},
    {"id": "A3", "name": "Intelligence Agent", "allowed_tools": ["passive_sandbox", "rdap_dns_tls_readonly", "authorised_blacklists"], "denied": ["private_login", "form_post", "active_scan"]},
    {"id": "A4", "name": "Correlation Agent", "allowed_tools": ["networkx_neo4j_graph", "dhash_matcher", "risk_engine"], "denied": ["auto_declare_ownership"]},
    {"id": "A5", "name": "Evidence Agent", "allowed_tools": ["worm_store", "sha256_hasher", "custody_logger"], "denied": ["delete_or_overwrite"]},
    {"id": "A6", "name": "Reporting Agent", "allowed_tools": ["docx_pdf_builder", "csv_xlsx_exporter", "verified_db_read"], "denied": ["send_notice", "auto_block_domain"]},
]


def check_ollama_status() -> Dict[str, Any]:
    try:
        import urllib.request

        req = urllib.request.Request(f"{OLLAMA_URL.rstrip('/')}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=1.2) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name") for m in data.get("models", [])]
                return {"online": True, "url": OLLAMA_URL, "configured_model": OLLAMA_MODEL, "models": models}
    except Exception:
        pass
    return {"online": False, "url": OLLAMA_URL, "configured_model": OLLAMA_MODEL, "mode": "Deterministic NLP/Rules Fallback Active"}


def _check_blacklist(domain: str) -> Dict[str, Any]:
    d = normalize_domain(domain)
    with get_db() as conn:
        sources = rows_to_dicts(conn.execute("SELECT * FROM blacklist_sources WHERE enabled = 1").fetchall())
    for src in sources:
        doms = [x.lower() for x in safe_json_loads(src.get("domains_json"), [])]
        if d in doms:
            return {
                "status": "Confirmed Blacklisted",
                "source": src["name"],
                "reliability": src["reliability"],
                "checked_at": utc_now_iso(),
                "reason": f"Exact domain match in {src['name']}",
            }
    return {"status": "Not Found", "source": "Authorised Local Feeds", "reliability": "High", "checked_at": utc_now_iso(), "reason": "No match in configured local blacklists."}


def run_six_agent_pipeline(complaint_id: str, actor_name: str, actor_role: str) -> Dict[str, Any]:
    """Executes all 6 controlled agents sequentially on a complaint and records auditable step telemetry."""
    offline_mode = get_setting("offline_mode", "true").lower() == "true"
    run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
    started = utc_now_iso()
    steps: List[Dict[str, Any]] = []

    with get_db() as conn:
        comp = conn.execute("SELECT * FROM complaints WHERE id = ?", (complaint_id,)).fetchone()
        if not comp:
            raise ValueError(f"Complaint {complaint_id} not found")
        comp = dict(comp)

    # ── 1. Complaint Agent ──
    site_type, fraud_type, conf, rationale = classify_fraud_narrative(comp["crime_additional_info"], comp["suspect_details"])
    loss = comp["claimed_loss"] or estimate_loss_amount(comp["crime_additional_info"])
    steps.append({
        "agent": "Complaint Agent",
        "status": "COMPLETED",
        "summary": f"Classified as '{fraud_type}' ({int(conf*100)}% advisory confidence). Estimated loss: ₹{loss:,.0f}.",
        "timestamp": utc_now_iso(),
    })

    # ── 2. Extraction Agent ──
    indicators = extract_indicators(comp["crime_additional_info"], comp["suspect_details"])
    summary = summarize_narrative(comp["crime_additional_info"], fraud_type, indicators, loss)
    now = utc_now_iso()
    with get_db() as conn:
        conn.execute(
            "UPDATE complaints SET ai_summary=?, ai_fraud_type=?, ai_confidence=?, claimed_loss=? WHERE id=?",
            (summary, fraud_type, conf, loss, complaint_id),
        )
        for ind in indicators:
            existing = conn.execute(
                "SELECT id, occurrence_count FROM indicators WHERE type = ? AND canonical_value = ?",
                (ind["type"], ind["canonical_value"]),
            ).fetchone()
            if existing:
                ind_id = existing["id"]
                conn.execute(
                    "UPDATE indicators SET last_seen = ?, occurrence_count = occurrence_count + 1 WHERE id = ?",
                    (now, ind_id),
                )
            else:
                ind_id = f"IND-{uuid.uuid4().hex[:8].upper()}"
                conn.execute(
                    """
                    INSERT INTO indicators (id, type, value, canonical_value, defanged_value, access_basis, first_seen, last_seen, occurrence_count)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (ind_id, ind["type"], ind["value"], ind["canonical_value"], ind["defanged_value"], comp["access_basis"], now, now),
                )
            conn.execute(
                """
                INSERT OR IGNORE INTO complaint_indicators (complaint_id, indicator_id, snippet, source_field)
                VALUES (?, ?, ?, ?)
                """,
                (complaint_id, ind_id, ind["snippet"], ind["source_field"]),
            )
            # Track social profiles
            if ind["type"] in ("Instagram", "Telegram", "Facebook", "WhatsApp"):
                sp_exists = conn.execute(
                    "SELECT id, complaint_ids_json FROM social_profiles WHERE platform = ? AND lower(handle) = ?",
                    (ind["type"], ind["value"].lower()),
                ).fetchone()
                if sp_exists:
                    cids = list(set(safe_json_loads(sp_exists["complaint_ids_json"], []) + [complaint_id]))
                    conn.execute("UPDATE social_profiles SET complaint_ids_json = ? WHERE id = ?", (json.dumps(cids), sp_exists["id"]))
                else:
                    conn.execute(
                        """
                        INSERT INTO social_profiles (
                            id, platform, handle, profile_url, display_name, bio_public, linked_urls_json,
                            access_basis, availability_status, complaint_ids_json, notes, first_seen
                        ) VALUES (?, ?, ?, ?, ?, ?, '[]', ?, 'Reported (Public Scope Only)', ?, 'Extracted from NCRP complaint', ?)
                        """,
                        (
                            f"SOC-{uuid.uuid4().hex[:8].upper()}", ind["type"], ind["value"],
                            f"https://instagram.com/{ind['canonical_value']}" if ind["type"] == "Instagram"
                            else (f"https://t.me/{ind['canonical_value']}" if ind["type"] == "Telegram" else ""),
                            ind["value"], "No private profile scraping performed. Public/complaint-level record only.",
                            comp["access_basis"], json.dumps([complaint_id]), now,
                        ),
                    )
    steps.append({
        "agent": "Extraction Agent",
        "status": "COMPLETED",
        "summary": f"Extracted {len(indicators)} normalized indicator(s) from Crime Additional Info & Suspect Details.",
        "timestamp": utc_now_iso(),
    })

    # ── 3, 4 & 5. Intelligence, Correlation & Evidence Agents for domains ──
    domains = list({ind["canonical_value"] for ind in indicators if ind["type"] == "Domain"})
    upis = [ind["value"] for ind in indicators if ind["type"] == "UPI"]
    ev_created = 0
    sites_processed = 0
    edges_created = 0

    for dom in domains[:5]:
        lookalike = detect_lookalike(dom)
        bl = _check_blacklist(dom)
        intel = passive_domain_lookup(dom, offline_mode=offline_mode)
        pay_modes = detect_payment_modes(comp["crime_additional_info"])
        pay_details = {
            "upi_ids": upis,
            "vpa_brand_mismatch": bool(upis and not dom.split(".")[0][:4] in upis[0].lower()),
            "gateway_name": "FastPay Desk (Unverified)" if "fastpay" in comp["crime_additional_info"].lower() else "",
            "gateway_domain": "pay-gateway-desk.xyz" if "fastpay" in comp["crime_additional_info"].lower() else "",
            "gateway_mismatch": "fastpay" in comp["crime_additional_info"].lower(),
            "cross_domain_checkout": "pay" in comp["crime_additional_info"].lower() and len(domains) >= 2,
            "beneficiary_visible": False,
            "qr_unidentified": "qr" in comp["crime_additional_info"].lower(),
            "mode_inconsistent": bool(upis and lookalike.get("is_lookalike")),
            "rotated_upi": len(upis) >= 2,
        }
        pay_risk = evaluate_payment_risk(
            domain=dom,
            visible_text="",
            complaint_text=comp["crime_additional_info"],
            payment_modes=pay_modes,
            payment_details=pay_details,
            upi_ids=upis,
        )
        enrichment_mode = "LOCAL_ONLY" if offline_mode else "LIVE_PASSIVE"
        web_risk = evaluate_website_risk(
            domain=dom,
            domain_intel=intel,
            blacklist_status=bl["status"],
            lookalike=lookalike,
            redirect_chain=[],
            visible_text="",
            complaint_text=comp["crime_additional_info"],
            payment_risk=pay_risk,
            complaint_count=1,
            shared_infra_count=0,
            repeated_upi_count=1 if upis else 0,
            visual_clone_match=False,
            enrichment_mode=enrichment_mode,
        )

        with get_db() as conn:
            existing_site = conn.execute("SELECT * FROM websites WHERE domain = ?", (dom,)).fetchone()
            if existing_site:
                cids = list(set(safe_json_loads(existing_site["complaint_ids_json"], []) + [complaint_id]))
                wid = existing_site["id"]
                conn.execute("UPDATE websites SET complaint_ids_json = ?, domain_status = 'Previously Reported' WHERE id = ?", (json.dumps(cids), wid))
            else:
                wid = f"WEB-{uuid.uuid4().hex[:8].upper()}"
                url = f"https://{dom}"
                shot_bytes, dhash = render_evidence_screenshot(
                    domain=dom,
                    final_url=url,
                    page_title=f"Passive Capture — {dom}",
                    fraud_type=fraud_type,
                    risk_level=web_risk["risk_level"],
                    payment_modes=pay_modes,
                    upi_ids=upis,
                    http_status=200,
                )
                ev = store_evidence(
                    artifact_type="Website Screenshot",
                    title=f"Passive Capture: {dom}",
                    content_bytes=shot_bytes,
                    filename_ext=".png",
                    mime_type="image/png",
                    source_method="Passive Read-Only Sandbox (Synthetic Offline Renderer)" if offline_mode else "Passive Sandbox Capture",
                    access_basis="PUBLIC_WEB",
                    case_ref=complaint_id,
                    related_website_id=wid,
                    related_indicator=dom,
                    perceptual_hash=dhash,
                    metadata={"url": url, "http_status": 200, "enrichment_mode": enrichment_mode},
                )
                ev_created += 1
                dom_status = "Blacklisted" if bl["status"] == "Confirmed Blacklisted" else "New"
                conn.execute(
                    """
                    INSERT INTO websites (
                        id, complaint_ids_json, url, final_url, domain, domain_status, access_status,
                        http_status, redirect_chain_json, page_title, visible_text, html_metadata_json,
                        page_elements_json, domain_intel_json, blacklist_status, blacklist_source,
                        blacklist_details_json, enrichment_mode, lookalike_json, payment_modes_json,
                        payment_details_json, payment_risk_json, website_risk_json, ai_website_type,
                        ai_fraud_type, ai_confidence, ai_rationale, human_verification, action_recommended,
                        screenshot_evidence_id, captured_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 200, '[]', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?)
                    """,
                    (
                        wid, json.dumps([complaint_id]), url, url, dom, dom_status,
                        "Accessible" if not offline_mode else "Offline Sandbox Preview",
                        f"{dom} — Captured Landing Page",
                        comp["crime_additional_info"][:400],
                        json.dumps({"enrichment_mode": enrichment_mode, "form_post_blocked": True}),
                        json.dumps({"login_page": "login" in comp["crime_additional_info"].lower(), "payment_page": bool(upis), "contact_info": True, "suspicious_claims": True}),
                        json.dumps(intel),
                        bl["status"], bl["source"], json.dumps(bl), enrichment_mode,
                        json.dumps(lookalike), json.dumps(pay_modes), json.dumps(pay_details),
                        json.dumps(pay_risk), json.dumps(web_risk), site_type, fraud_type, conf,
                        rationale, "Notice" if web_risk["risk_level"] in ("High", "Critical") else "Monitor",
                        ev["id"], now,
                    ),
                )
            sites_processed += 1

            # Graph relationship: Complaint -> Domain
            add_relationship_if_new(
                source_node_id=f"CMP:{complaint_id}",
                target_node_id=f"DOM:{dom}",
                source_label=complaint_id,
                target_label=dom,
                source_type="Complaint",
                target_type="Domain",
                relationship_type="PUBLICLY_DOCUMENTED_INTERACTION",
                access_basis=comp["access_basis"],
                confidence=90,
                why_related=f"Domain '{dom}' was explicitly extracted from NCRP complaint {complaint_id}.",
                evidence_refs=[{"id": complaint_id, "type": "NCRP Complaint"}],
                limitations="Complaint mention reflects victim report; requires investigator verification.",
            )
            edges_created += 1

            for ind in indicators:
                if ind["type"] in ("Instagram", "Telegram", "Facebook", "WhatsApp", "UPI", "Email", "Phone"):
                    nid = f"{ind['type'].upper()[:3]}:{ind['canonical_value']}"
                    add_relationship_if_new(
                        source_node_id=f"CMP:{complaint_id}",
                        target_node_id=nid,
                        source_label=complaint_id,
                        target_label=ind["value"],
                        source_type="Complaint",
                        target_type=ind["type"],
                        relationship_type="SAME_PUBLIC_IDENTIFIER",
                        access_basis=comp["access_basis"],
                        confidence=86,
                        why_related=f"Indicator '{ind['value']}' co-occurs with '{dom}' inside complaint {complaint_id}.",
                        evidence_refs=[{"id": complaint_id, "type": "NCRP Complaint"}],
                        limitations="Co-occurrence does not prove common ownership.",
                    )
                    add_relationship_if_new(
                        source_node_id=nid,
                        target_node_id=f"DOM:{dom}",
                        source_label=ind["value"],
                        target_label=dom,
                        source_type=ind["type"],
                        target_type="Domain",
                        relationship_type="PUBLICLY_DOCUMENTED_INTERACTION",
                        access_basis=comp["access_basis"],
                        confidence=72,
                        why_related=f"Both '{ind['value']}' and '{dom}' were referenced together in complaint {complaint_id}.",
                        evidence_refs=[{"id": complaint_id, "type": "NCRP Complaint"}],
                        limitations="Association requires human verification; does not confirm common account owner.",
                    )
                    edges_created += 2

    steps.extend([
        {"agent": "Intelligence Agent", "status": "COMPLETED", "summary": f"Inspected {sites_processed} domain(s) in {'LOCAL_ONLY (honest offline)' if offline_mode else 'LIVE_PASSIVE'} mode.", "timestamp": utc_now_iso()},
        {"agent": "Correlation Agent", "status": "COMPLETED", "summary": f"Added {edges_created} provenance-tagged graph link(s).", "timestamp": utc_now_iso()},
        {"agent": "Evidence Agent", "status": "COMPLETED", "summary": f"Preserved {ev_created} new SHA-256 hashed artifact(s) in Evidence Vault.", "timestamp": utc_now_iso()},
        {"agent": "Reporting Agent", "status": "PAUSED_HUMAN_GATE", "summary": "Queued for mandatory officer verification before Section 79(3)(b) notice export.", "timestamp": utc_now_iso()},
    ])

    finished = utc_now_iso()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO agent_runs (id, trigger_ref, status, steps_json, started_at, finished_at) VALUES (?, ?, 'AWAITING_HUMAN_REVIEW', ?, ?, ?)",
            (run_id, complaint_id, json.dumps(steps), started, finished),
        )
    log_audit(actor_name, actor_role, "AGENT_PIPELINE_RUN", complaint_id, f"Run {run_id}: {len(indicators)} indicators, {sites_processed} sites, {ev_created} evidence artifacts.")

    return {
        "run_id": run_id,
        "complaint_id": complaint_id,
        "status": "AWAITING_HUMAN_REVIEW",
        "indicators_found": len(indicators),
        "websites_processed": sites_processed,
        "evidence_created": ev_created,
        "edges_created": edges_created,
        "steps": steps,
    }
