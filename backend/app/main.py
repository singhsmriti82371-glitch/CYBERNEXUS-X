from __future__ import annotations

import io
import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .auth import Actor, get_actor, log_audit, require_perm, utc_now_iso
from .config import APP_TITLE, APP_VERSION, SAMPLE_DIR
from .database import get_db, get_setting, init_db, rows_to_dicts, safe_json_loads, set_setting
from .engines.agents import AGENT_SPECS, check_ollama_status, run_six_agent_pipeline
from .engines.correlation import add_relationship_if_new, build_graph_payload, find_shortest_path
from .engines.evidence_vault import (
    get_chain_of_custody,
    list_evidence,
    store_evidence,
    toggle_tamper_demo,
    verify_evidence,
)
from .engines.extractor import (
    classify_fraud_narrative,
    estimate_loss_amount,
    extract_indicators,
    summarize_narrative,
)
from .engines.monitoring import list_alerts_and_snapshots, run_monitoring_check
from .engines.notices_export import (
    build_consolidated_24_fields,
    export_csv_bytes,
    export_xlsx_bytes,
    generate_notice_docx,
    generate_notice_pdf,
)
from .engines.passive_inspector import decode_qr_bytes
from .engines.scoring import get_rule_version_hash, get_thresholds, load_active_rules
from .engines.seed import seed_if_empty
from .schemas import (
    ACCESS_BASIS_TYPES,
    AgentRunRequest,
    BLACKLIST_STATUSES,
    BlacklistSourceRequest,
    CategoryCreateRequest,
    DOMAIN_STATUSES,
    DisclosureImportRequest,
    FAILED_ACCESS_REASONS,
    MONITORING_CHANGE_TYPES,
    ModeToggleRequest,
    MonitorRunRequest,
    NoticeApprovalRequest,
    NoticeCreateRequest,
    PAYMENT_MODES,
    RELATIONSHIP_TYPES,
    ROLES,
    RelationshipVerifyRequest,
    RuleCreateRequest,
    RuleUpdateRequest,
    ThresholdUpdateRequest,
    VerificationRequest,
)

app = FastAPI(title=APP_TITLE, version=APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    seed_if_empty()


def _hydrate_website(w: Dict[str, Any]) -> Dict[str, Any]:
    return {
        **w,
        "complaint_ids": safe_json_loads(w.pop("complaint_ids_json", "[]"), []),
        "redirect_chain": safe_json_loads(w.pop("redirect_chain_json", "[]"), []),
        "html_metadata": safe_json_loads(w.pop("html_metadata_json", "{}"), {}),
        "page_elements": safe_json_loads(w.pop("page_elements_json", "{}"), {}),
        "domain_intel": safe_json_loads(w.pop("domain_intel_json", "{}"), {}),
        "blacklist_details": safe_json_loads(w.pop("blacklist_details_json", "{}"), {}),
        "lookalike": safe_json_loads(w.pop("lookalike_json", "{}"), {}),
        "payment_modes": safe_json_loads(w.pop("payment_modes_json", "[]"), []),
        "payment_details": safe_json_loads(w.pop("payment_details_json", "{}"), {}),
        "payment_risk": safe_json_loads(w.pop("payment_risk_json", "{}"), {}),
        "website_risk": safe_json_loads(w.pop("website_risk_json", "{}"), {}),
        "confirmed_red_flags": safe_json_loads(w.pop("confirmed_red_flags_json", "[]"), []),
    }


# ── System Health, Meta & Mode Switch ──────────────────────────────────────

@app.get("/api/health")
def health() -> Dict[str, Any]:
    offline_mode = get_setting("offline_mode", "true").lower() == "true"
    return {
        "status": "ok",
        "app": APP_TITLE,
        "version": APP_VERSION,
        "offline_mode": offline_mode,
        "ollama": check_ollama_status(),
        "database": "SQLite WAL (Dual-Mode Local Fallback — Postgres Ready)",
        "graph_engine": "NetworkX (Dual-Mode Local Fallback — Neo4j Ready)",
        "rule_version_hash": get_rule_version_hash(),
        "agents": AGENT_SPECS,
        "taxonomies": {
            "domain_statuses": DOMAIN_STATUSES,
            "failed_access_reasons": FAILED_ACCESS_REASONS,
            "blacklist_statuses": BLACKLIST_STATUSES,
            "payment_modes": PAYMENT_MODES,
            "monitoring_change_types": MONITORING_CHANGE_TYPES,
            "relationship_types": RELATIONSHIP_TYPES,
            "access_basis_types": ACCESS_BASIS_TYPES,
            "roles": ROLES,
        },
    }


@app.post("/api/system/mode")
def toggle_mode(req: ModeToggleRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    set_setting("offline_mode", "true" if req.offline_mode else "false", utc_now_iso())
    log_audit(actor.name, actor.role, "MODE_SWITCH", "system", f"Switched to {'LOCAL_ONLY (Offline)' if req.offline_mode else 'LIVE_PASSIVE'}.")
    return {"offline_mode": req.offline_mode, "label": "LOCAL_ONLY (Offline)" if req.offline_mode else "LIVE_PASSIVE"}


# ── Dashboard / Command Centre ─────────────────────────────────────────────

@app.get("/api/dashboard")
def dashboard() -> Dict[str, Any]:
    with get_db() as conn:
        complaints = rows_to_dicts(conn.execute("SELECT * FROM complaints").fetchall())
        indicators = rows_to_dicts(conn.execute("SELECT * FROM indicators").fetchall())
        websites = [_hydrate_website(w) for w in rows_to_dicts(conn.execute("SELECT * FROM websites").fetchall())]
        rels = rows_to_dicts(conn.execute("SELECT * FROM relationships").fetchall())
        evidence = rows_to_dicts(conn.execute("SELECT id, artifact_type, captured_at FROM evidence_artifacts").fetchall())
        alerts = rows_to_dicts(conn.execute("SELECT * FROM change_alerts ORDER BY detected_at DESC LIMIT 6").fetchall())
        notices = rows_to_dicts(conn.execute("SELECT id, notice_status, domain FROM draft_notices").fetchall())
        runs = rows_to_dicts(conn.execute("SELECT * FROM agent_runs ORDER BY started_at DESC LIMIT 5").fetchall())

    total_loss = sum(float(c.get("claimed_loss") or 0) for c in complaints)
    risk_counts = {"Low": 0, "Medium": 0, "High": 0, "Critical": 0}
    fraud_counts: Dict[str, int] = {}
    pay_mode_counts: Dict[str, int] = {}
    domain_status_counts: Dict[str, int] = {}
    pending_queue: List[Dict[str, Any]] = []

    for w in websites:
        rl = w["website_risk"].get("risk_level", "Low")
        risk_counts[rl] = risk_counts.get(rl, 0) + 1
        ft = w.get("verified_fraud_type") or w.get("ai_fraud_type") or "Other"
        fraud_counts[ft] = fraud_counts.get(ft, 0) + 1
        ds = w.get("domain_status", "New")
        domain_status_counts[ds] = domain_status_counts.get(ds, 0) + 1
        for pm in w.get("payment_modes", []):
            pay_mode_counts[pm] = pay_mode_counts.get(pm, 0) + 1
        if w.get("human_verification") == "Pending":
            pending_queue.append({
                "id": w["id"],
                "domain": w["domain"],
                "ai_fraud_type": w["ai_fraud_type"],
                "risk_level": rl,
                "red_flag_percentage": w["website_risk"].get("red_flag_percentage", 0),
                "enrichment_mode": w["enrichment_mode"],
            })

    rel_type_counts: Dict[str, int] = {}
    for r in rels:
        rel_type_counts[r["relationship_type"]] = rel_type_counts.get(r["relationship_type"], 0) + 1

    ind_type_counts: Dict[str, int] = {}
    for i in indicators:
        ind_type_counts[i["type"]] = ind_type_counts.get(i["type"], 0) + 1

    return {
        "kpis": {
            "total_complaints": len(complaints),
            "total_indicators": len(indicators),
            "analyzed_websites": len(websites),
            "high_critical_sites": risk_counts["High"] + risk_counts["Critical"],
            "pending_verifications": len(pending_queue),
            "verified_evidence": len(evidence),
            "draft_notices": len(notices),
            "open_alerts": sum(1 for a in alerts if not a.get("acknowledged")),
            "total_claimed_loss": total_loss,
            "connected_relationships": len(rels),
        },
        "risk_distribution": [{"name": k, "value": v} for k, v in risk_counts.items()],
        "fraud_categories": [{"name": k, "value": v} for k, v in sorted(fraud_counts.items(), key=lambda x: -x[1])[:8]],
        "payment_modes": [{"name": k, "value": v} for k, v in sorted(pay_mode_counts.items(), key=lambda x: -x[1])[:8]],
        "domain_statuses": [{"name": k, "value": v} for k, v in domain_status_counts.items()],
        "relationship_types": [{"name": k, "value": v} for k, v in rel_type_counts.items()],
        "indicator_types": [{"name": k, "value": v} for k, v in sorted(ind_type_counts.items(), key=lambda x: -x[1])],
        "pending_queue": sorted(pending_queue, key=lambda x: -x["red_flag_percentage"]),
        "recent_alerts": alerts,
        "recent_runs": [{**r, "steps": safe_json_loads(r.pop("steps_json", "[]"), [])} for r in runs],
        "offline_mode": get_setting("offline_mode", "true").lower() == "true",
    }


# ── Complaints & NCRP XLSX/CSV Upload ──────────────────────────────────────

@app.get("/api/complaints")
def list_complaints(q: Optional[str] = Query(default=None), cluster_id: Optional[str] = Query(default=None)) -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = rows_to_dicts(conn.execute("SELECT * FROM complaints ORDER BY ingested_at DESC, id DESC").fetchall())
        out = []
        for c in rows:
            if cluster_id and cluster_id != "ALL" and c.get("cluster_id") != cluster_id:
                continue
            if q:
                ql = q.lower()
                if ql not in c["id"].lower() and ql not in c["crime_additional_info"].lower() and ql not in (c.get("suspect_details") or "").lower() and ql not in (c.get("ai_fraud_type") or "").lower():
                    continue
            inds = rows_to_dicts(
                conn.execute(
                    """
                    SELECT i.id, i.type, i.value, i.defanged_value, i.access_basis, ci.snippet, ci.source_field
                    FROM complaint_indicators ci
                    JOIN indicators i ON i.id = ci.indicator_id
                    WHERE ci.complaint_id = ?
                    """,
                    (c["id"],),
                ).fetchall()
            )
            c["indicators"] = inds
            out.append(c)
        return out


@app.post("/api/complaints/upload")
async def upload_complaints(file: UploadFile = File(...), actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    require_perm(actor, "ingest")
    content = await file.read()
    fname = (file.filename or "upload.csv").lower()

    rows_data: List[Dict[str, Any]] = []
    try:
        if fname.endswith(".xlsx") or fname.endswith(".xls"):
            import openpyxl  # type: ignore

            wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            ws = wb.active
            header_vals = [str(cell.value or "").strip() for cell in next(ws.iter_rows(min_row=1, max_row=1))]
            for r in ws.iter_rows(min_row=2, values_only=True):
                if not any(r):
                    continue
                rows_data.append({header_vals[i]: ("" if r[i] is None else str(r[i])) for i in range(min(len(header_vals), len(r)))})
        else:
            import csv

            decoded = content.decode("utf-8-sig", errors="replace")
            reader = csv.DictReader(io.StringIO(decoded))
            rows_data = [dict(r) for r in reader if any((v or "").strip() for v in r.values())]
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse uploaded file: {exc}")

    def pick(row: Dict[str, Any], candidates: List[str], default: str = "") -> str:
        low_map = {k.lower().strip(): v for k, v in row.items()}
        for cand in candidates:
            for k, v in low_map.items():
                if cand in k and str(v).strip():
                    return str(v).strip()
        return default

    ingested_ids: List[str] = []
    skipped = 0
    now = utc_now_iso()
    agent_summaries: List[Dict[str, Any]] = []

    for idx, row in enumerate(rows_data, 1):
        cid = pick(row, ["complaint id", "acknowledgement", "ack", "id"], f"NCRP-UPL-{uuid.uuid4().hex[:6].upper()}")
        info = pick(row, ["crime additional information", "additional info", "description", "narrative", "details"])
        suspect = pick(row, ["suspect details", "suspect", "accused"])
        if not info and not suspect:
            skipped += 1
            continue
        cdate = pick(row, ["date", "complaint date"], now[:10])
        region = pick(row, ["state", "district", "location"], "Unspecified")
        rcat = pick(row, ["category", "type", "crime"], "Cyber Fraud")
        loss_str = pick(row, ["loss", "amount", "claimed"], "0").replace(",", "").replace("₹", "")
        try:
            loss = float(loss_str)
        except Exception:
            loss = estimate_loss_amount(info)

        _, ftype, conf, _ = classify_fraud_narrative(info, suspect)
        inds = extract_indicators(info, suspect)
        summ = summarize_narrative(info, ftype, inds, loss)

        with get_db() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO complaints (
                    id, complaint_date, state_district, reported_category, claimed_loss,
                    crime_additional_info, suspect_details, ai_summary, ai_fraud_type,
                    ai_confidence, cluster_id, access_basis, source_file, ingested_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'CL-NEW', 'NCRP_COMPLAINT', ?, ?)
                """,
                (cid, cdate, region, rcat, loss, info, suspect, summ, ftype, conf, file.filename or "upload", now),
            )
        res = run_six_agent_pipeline(cid, actor.name, actor.role)
        ingested_ids.append(cid)
        agent_summaries.append(res)

    log_audit(actor.name, actor.role, "NCRP_BATCH_UPLOAD", file.filename or "upload", f"Ingested {len(ingested_ids)} complaints, skipped {skipped}.")
    return {"ingested": len(ingested_ids), "skipped": skipped, "complaint_ids": ingested_ids, "agent_runs": agent_summaries}


@app.post("/api/complaints/disclosure")
def import_disclosure(req: DisclosureImportRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    """Lawful import for VICTIM_SUBMITTED or AUTHORISED_DISCLOSURE records — never bypasses privacy controls."""
    require_perm(actor, "ingest")
    if req.access_basis not in ("VICTIM_SUBMITTED", "AUTHORISED_DISCLOSURE"):
        raise HTTPException(status_code=400, detail="access_basis must be VICTIM_SUBMITTED or AUTHORISED_DISCLOSURE")
    payload_bytes = json.dumps(req.model_dump(), indent=2).encode("utf-8")
    ev = store_evidence(
        artifact_type="Authorised Disclosure" if req.access_basis == "AUTHORISED_DISCLOSURE" else "Victim-Submitted Record",
        title=f"{req.access_basis}: {req.source_label}",
        content_bytes=payload_bytes,
        filename_ext=".json",
        mime_type="application/json",
        source_method=f"Lawful Import ({req.source_label})",
        access_basis=req.access_basis,
        case_ref=req.related_complaint_id or "",
        metadata={"notes": req.notes, "indicators": req.indicators},
        captured_by=actor.name,
        actor_role=actor.role,
    )
    extracted = req.indicators or extract_indicators(req.raw_content)
    now = utc_now_iso()
    linked = 0
    for ind in extracted:
        itype = ind.get("type", "Other")
        val = str(ind.get("value", "")).strip()
        if not val:
            continue
        with get_db() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO indicators (id, type, value, canonical_value, defanged_value, access_basis, first_seen, last_seen, occurrence_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (f"IND-{uuid.uuid4().hex[:8].upper()}", itype, val, val.lower().lstrip("@"), val, req.access_basis, now, now),
            )
        if req.related_complaint_id:
            add_relationship_if_new(
                source_node_id=f"CMP:{req.related_complaint_id}",
                target_node_id=f"{itype.upper()[:3]}:{val.lower().lstrip('@')}",
                source_label=req.related_complaint_id,
                target_label=val,
                source_type="Complaint",
                target_type=itype,
                relationship_type="PUBLICLY_DOCUMENTED_INTERACTION" if req.access_basis == "VICTIM_SUBMITTED" else "SAME_PUBLIC_IDENTIFIER",
                access_basis=req.access_basis,
                confidence=88 if req.access_basis == "AUTHORISED_DISCLOSURE" else 75,
                why_related=f"Lawfully imported via {req.access_basis} ({req.source_label}).",
                evidence_refs=[{"id": ev["id"], "type": req.access_basis}],
                limitations="Requires officer verification prior to notice generation.",
            )
            linked += 1
    log_audit(actor.name, actor.role, "LAWFUL_DISCLOSURE_IMPORT", ev["id"], f"{req.access_basis} from '{req.source_label}' ({linked} graph links).")
    return {"evidence": ev, "indicators_imported": len(extracted), "links_created": linked}


@app.post("/api/agents/run")
def run_agents(req: AgentRunRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    require_perm(actor, "run_agents")
    if req.complaint_id:
        return run_six_agent_pipeline(req.complaint_id, actor.name, actor.role)
    with get_db() as conn:
        first = conn.execute("SELECT id FROM complaints ORDER BY ingested_at DESC LIMIT 1").fetchone()
    if not first:
        raise HTTPException(status_code=404, detail="No complaints found")
    return run_six_agent_pipeline(first["id"], actor.name, actor.role)


# ── Websites, Risk Profiles & Human Verification ──────────────────────────

@app.get("/api/websites")
def list_websites(
    risk_level: Optional[str] = Query(default=None),
    verification: Optional[str] = Query(default=None),
    domain_status: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
) -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = [_hydrate_website(w) for w in rows_to_dicts(conn.execute("SELECT * FROM websites ORDER BY captured_at DESC").fetchall())]
    out = []
    for w in rows:
        if risk_level and risk_level != "ALL" and w["website_risk"].get("risk_level") != risk_level:
            continue
        if verification and verification != "ALL" and w.get("human_verification") != verification:
            continue
        if domain_status and domain_status != "ALL" and w.get("domain_status") != domain_status:
            continue
        if q:
            ql = q.lower()
            if ql not in w["domain"].lower() and ql not in (w.get("ai_fraud_type") or "").lower() and ql not in (w.get("page_title") or "").lower():
                continue
        out.append(w)
    return out


@app.post("/api/websites/{website_id}/verify")
def verify_website(website_id: str, req: VerificationRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    require_perm(actor, "verify")
    now = utc_now_iso()
    with get_db() as conn:
        w = conn.execute("SELECT * FROM websites WHERE id = ?", (website_id,)).fetchone()
        if not w:
            raise HTTPException(status_code=404, detail="Website not found")
        conn.execute(
            """
            UPDATE websites SET
                human_verification = ?,
                verified_website_type = COALESCE(?, verified_website_type, ai_website_type),
                verified_fraud_type = COALESCE(?, verified_fraud_type, ai_fraud_type),
                reviewer_remarks = ?,
                confirmed_red_flags_json = ?,
                action_recommended = COALESCE(?, action_recommended),
                verified_by = ?,
                verified_at = ?
            WHERE id = ?
            """,
            (
                req.verification_status, req.verified_website_type, req.verified_fraud_type,
                req.reviewer_remarks or "", json.dumps(req.confirmed_red_flags or []),
                req.action_recommended, actor.name, now, website_id,
            ),
        )
        updated = _hydrate_website(dict(conn.execute("SELECT * FROM websites WHERE id = ?", (website_id,)).fetchone()))
    log_audit(actor.name, actor.role, "HUMAN_WEBSITE_VERIFICATION", website_id, f"Status={req.verification_status}, Category={updated.get('verified_website_type')}, Remarks={req.reviewer_remarks}")
    return updated


# ── Social Identity Explorer ───────────────────────────────────────────────

@app.get("/api/social-profiles")
def list_social_profiles() -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = rows_to_dicts(conn.execute("SELECT * FROM social_profiles ORDER BY platform, handle").fetchall())
        for r in rows:
            r["linked_urls"] = safe_json_loads(r.pop("linked_urls_json", "[]"), [])
            r["complaint_ids"] = safe_json_loads(r.pop("complaint_ids_json", "[]"), [])
        return rows


# ── Fraud Intelligence Graph & Provenance Engine ───────────────────────────

@app.get("/api/graph")
def get_graph(
    cluster_id: Optional[str] = Query(default=None),
    rel_type: Optional[str] = Query(default=None),
    min_confidence: int = Query(default=0),
    q: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    return build_graph_payload(cluster_id=cluster_id, rel_type=rel_type, min_confidence=min_confidence, search=q)


@app.get("/api/graph/shortest-path")
def shortest_path(source: str = Query(...), target: str = Query(...)) -> Dict[str, Any]:
    return find_shortest_path(source, target)


@app.post("/api/relationships/{rel_id}/verify")
def verify_relationship(rel_id: str, req: RelationshipVerifyRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    if req.attribution_asserted:
        require_perm(actor, "attribute")
    else:
        require_perm(actor, "verify")
    now = utc_now_iso()
    with get_db() as conn:
        rel = conn.execute("SELECT * FROM relationships WHERE id = ?", (rel_id,)).fetchone()
        if not rel:
            raise HTTPException(status_code=404, detail="Relationship not found")
        if req.attribution_asserted and not req.supporting_evidence_id:
            raise HTTPException(status_code=400, detail="Formal attribution assertion requires an attached supporting evidence artifact ID (e.g., Authorised Disclosure).")
        conn.execute(
            """
            UPDATE relationships SET
                verification_status = ?, officer_remarks = ?, attribution_asserted = ?,
                verified_by = ?, verified_at = ?
            WHERE id = ?
            """,
            (req.verification_status, req.officer_remarks or "", 1 if req.attribution_asserted else 0, actor.name, now, rel_id),
        )
        updated = dict(conn.execute("SELECT * FROM relationships WHERE id = ?", (rel_id,)).fetchone())
        updated["evidence_refs"] = safe_json_loads(updated.pop("evidence_refs_json", "[]"), [])
    log_audit(actor.name, actor.role, "RELATIONSHIP_VERIFIED", rel_id, f"Status={req.verification_status}, AttributionAsserted={req.attribution_asserted}")
    return updated


# ── Evidence Vault, QR Passive Decoder & SHA-256 Tamper Demo ───────────────

@app.get("/api/evidence")
def api_list_evidence() -> List[Dict[str, Any]]:
    return list_evidence()


@app.get("/api/evidence/{artifact_id}/file")
def api_evidence_file(artifact_id: str) -> Response:
    with get_db() as conn:
        row = conn.execute("SELECT file_path, mime_type, title FROM evidence_artifacts WHERE id = ?", (artifact_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Artifact not found")
        p = Path(row["file_path"])
        if not p.exists():
            raise HTTPException(status_code=404, detail="Underlying evidence file missing")
        return FileResponse(str(p), media_type=row["mime_type"], filename=p.name)


@app.post("/api/evidence/{artifact_id}/verify")
def api_verify_evidence(artifact_id: str, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    try:
        res = verify_evidence(artifact_id, actor.name, actor.role)
        log_audit(actor.name, actor.role, "SHA256_VERIFY", artifact_id, f"Integrity={res['integrity_status']}")
        return res
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Artifact not found")


@app.post("/api/evidence/{artifact_id}/tamper-demo")
def api_tamper_demo(artifact_id: str, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    require_perm(actor, "ingest")
    try:
        return toggle_tamper_demo(artifact_id, actor.name, actor.role)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Artifact not found")


@app.get("/api/evidence/{artifact_id}/custody")
def api_custody(artifact_id: str) -> List[Dict[str, Any]]:
    return get_chain_of_custody(artifact_id)


@app.post("/api/evidence/decode-qr")
async def api_decode_qr(
    file: UploadFile = File(...),
    case_ref: str = Form(default=""),
    actor: Actor = Depends(get_actor),
) -> Dict[str, Any]:
    """Passively decodes a QR image and preserves it in the Evidence Vault with SHA-256 hash."""
    require_perm(actor, "ingest")
    data = await file.read()
    decoded = decode_qr_bytes(data)
    ext = Path(file.filename or "qr.png").suffix or ".png"
    ev = store_evidence(
        artifact_type="QR Code Image",
        title=f"Uploaded QR Decode: {decoded.get('vpa') or file.filename}",
        content_bytes=data,
        filename_ext=ext,
        mime_type=file.content_type or "image/png",
        source_method=f"Passive QR Decode ({decoded.get('method')})",
        access_basis="VICTIM_SUBMITTED",
        case_ref=case_ref,
        related_indicator=decoded.get("vpa", ""),
        metadata=decoded,
        captured_by=actor.name,
        actor_role=actor.role,
    )
    log_audit(actor.name, actor.role, "QR_PASSIVE_DECODE", ev["id"], f"Decoded={decoded.get('decoded')}, VPA={decoded.get('vpa', 'none')}")
    return {"decode_result": decoded, "evidence": ev}


# ── Consolidated 24-Field Output, Exports & Draft Section 79(3)(b) Notices ─

@app.get("/api/reports/consolidated")
def api_consolidated() -> List[Dict[str, Any]]:
    return build_consolidated_24_fields()


@app.get("/api/exports/consolidated.{fmt}")
def api_export_consolidated(fmt: str, actor: Actor = Depends(get_actor)) -> Response:
    require_perm(actor, "export")
    records = build_consolidated_24_fields()
    log_audit(actor.name, actor.role, "EXPORT_CONSOLIDATED", fmt.upper(), f"Exported {len(records)} 24-field website records.")
    if fmt == "csv":
        return Response(
            content=export_csv_bytes(records),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="CYBERNEXUS_X_Consolidated_24Fields.csv"'},
        )
    elif fmt == "xlsx":
        return Response(
            content=export_xlsx_bytes(records),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="CYBERNEXUS_X_Consolidated_24Fields.xlsx"'},
        )
    elif fmt == "json":
        manifest = {
            "platform": APP_TITLE,
            "generated_at_utc": utc_now_iso(),
            "rule_version_hash": get_rule_version_hash(),
            "total_records": len(records),
            "records": records,
            "evidence_manifest": [
                {"id": e["id"], "type": e["artifact_type"], "sha256_hash": e["sha256_hash"], "captured_at": e["captured_at"], "access_basis": e["access_basis"]}
                for e in list_evidence()
            ],
        }
        return JSONResponse(content=manifest)
    raise HTTPException(status_code=400, detail="Unsupported format. Use csv, xlsx, or json.")


@app.get("/api/notices")
def api_list_notices() -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = rows_to_dicts(conn.execute("SELECT * FROM draft_notices ORDER BY created_at DESC").fetchall())
        for r in rows:
            r["evidence_hashes"] = safe_json_loads(r.pop("evidence_hashes_json", "[]"), [])
        return rows


@app.post("/api/notices")
def api_create_notice(req: NoticeCreateRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    require_perm(actor, "create_notice")
    with get_db() as conn:
        wrow = conn.execute("SELECT * FROM websites WHERE id = ?", (req.website_id,)).fetchone()
        if not wrow:
            raise HTTPException(status_code=404, detail="Website not found")
        w = _hydrate_website(dict(wrow))
        ev_rows = rows_to_dicts(
            conn.execute("SELECT id, artifact_type, sha256_hash FROM evidence_artifacts WHERE related_website_id = ? OR id = ?", (req.website_id, w.get("screenshot_evidence_id") or "")).fetchall()
        )
        cat_name = w.get("verified_website_type") or w.get("ai_website_type")
        cat_row = conn.execute("SELECT template_clause FROM custom_categories WHERE name = ?", (cat_name,)).fetchone()
        clause = cat_row["template_clause"] if cat_row else f"The reported online resource exhibits verified indicators of '{cat_name}'."

    nid = f"NTC-{uuid.uuid4().hex[:6].upper()}"
    ref = req.reference_number or f"CCW/SEC79/2026/{nid.split('-')[1]}"
    rv_hash = get_rule_version_hash()
    now = utc_now_iso()
    verif_note = (
        f"Human Verification Status: {w['human_verification']} (Verified by: {w.get('verified_by') or 'Pending Officer Review'})"
    )
    body = (
        f"Subject: Draft Notice under Section 79(3)(b) of the Information Technology Act, 2000 "
        f"regarding unlawful resource '{w['domain']}' ({w['url']}).\n\n"
        f"1. Classification & Justification ({cat_name}): {clause}\n\n"
        f"2. Investigation Summary: Linked NCRP complaint(s): {', '.join(w['complaint_ids']) or 'N/A'}. "
        f"Website Risk Score: {w['website_risk'].get('red_flag_percentage', 0)}% ({w['website_risk'].get('risk_level')}), "
        f"triggered {w['website_risk'].get('num_red_flags', 0)} of {w['website_risk'].get('num_applicable_criteria', 0)} applicable criteria. "
        f"Blacklist Status: {w['blacklist_status']} ({w['blacklist_source']}). {verif_note}.\n\n"
        f"3. Payment Indicators: Modes detected: {', '.join(w['payment_modes']) or 'None'}. "
        f"Payment Risk: {w['payment_risk'].get('payment_risk_percentage', 0)}%.\n\n"
        f"4. Requested Action (Pending Human Approval): Upon final sign-off by the Authorised Officer, "
        f"kindly disable access to the cited unlawful resource and preserve registration, access, and transaction metadata."
        + (f"\n\n5. Officer Remarks: {req.custom_notes}" if req.custom_notes else "")
        + "\n\nIMPORTANT: Watermarked DRAFT only. No automatic dispatch or blocking action has been executed."
    )
    notice_obj = {
        "id": nid,
        "reference_number": ref,
        "website_id": req.website_id,
        "domain": w["domain"],
        "intermediary_type": req.intermediary_type,
        "intermediary_name": req.intermediary_name,
        "intermediary_email": req.intermediary_email or "",
        "verified_category": cat_name,
        "notice_status": "DRAFT",
        "rule_version_hash": rv_hash,
        "evidence_hashes_json": json.dumps(ev_rows),
        "notice_text": body,
        "created_by": f"{req.officer_name} ({req.officer_designation})" if req.officer_name else actor.name,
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
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'DRAFT', ?, ?, ?, ?, ?, ?, NULL, '', ?, ?)
            """,
            (
                nid, ref, req.website_id, w["domain"], req.intermediary_type, req.intermediary_name,
                notice_obj["intermediary_email"], cat_name, rv_hash, notice_obj["evidence_hashes_json"],
                body, docx_p, pdf_p, notice_obj["created_by"], now, now,
            ),
        )
    log_audit(actor.name, actor.role, "DRAFT_NOTICE_CREATED", nid, f"Generated DOCX+PDF draft for {w['domain']} ({req.intermediary_type}).")
    return {**notice_obj, "evidence_hashes": ev_rows}


@app.post("/api/notices/{notice_id}/approve")
def api_approve_notice(notice_id: str, req: NoticeApprovalRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    if req.status == "Approved":
        require_perm(actor, "approve_notice")
    else:
        require_perm(actor, "recommend_notice")
    now = utc_now_iso()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM draft_notices WHERE id = ?", (notice_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Notice not found")
        conn.execute(
            "UPDATE draft_notices SET notice_status = ?, approved_by = ?, remarks = ?, updated_at = ? WHERE id = ?",
            (req.status, actor.name if req.status == "Approved" else row["approved_by"], req.remarks or "", now, notice_id),
        )
        updated = dict(conn.execute("SELECT * FROM draft_notices WHERE id = ?", (notice_id,)).fetchone())
    # Regenerate DOCX/PDF with updated status stamp
    generate_notice_docx(updated)
    generate_notice_pdf(updated)
    log_audit(actor.name, actor.role, "NOTICE_STATUS_CHANGE", notice_id, f"Status={req.status}, Remarks={req.remarks}")
    updated["evidence_hashes"] = safe_json_loads(updated.pop("evidence_hashes_json", "[]"), [])
    return updated


@app.get("/api/notices/{notice_id}/download/{fmt}")
def api_download_notice(notice_id: str, fmt: str) -> Response:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM draft_notices WHERE id = ?", (notice_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Notice not found")
        p = Path(row["docx_path"] if fmt == "docx" else row["pdf_path"])
        if not p.exists():
            if fmt == "docx":
                p = Path(generate_notice_docx(dict(row)))
            else:
                p = Path(generate_notice_pdf(dict(row)))
        media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document" if fmt == "docx" else "application/pdf"
        return FileResponse(str(p), media_type=media, filename=f"{notice_id}_Sec79_3_b_DRAFT.{fmt}")


# ── Monitoring & Alerts (11 Drift Vectors) ─────────────────────────────────

@app.get("/api/monitoring")
def api_get_monitoring() -> Dict[str, Any]:
    return list_alerts_and_snapshots()


@app.post("/api/monitoring/run")
def api_run_monitoring(req: MonitorRunRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    require_perm(actor, "monitor")
    res = run_monitoring_check(website_id=req.website_id, simulate_drift=req.simulate_drift)
    log_audit(actor.name, actor.role, "MONITORING_RECHECK", req.website_id or "ALL", f"Checked {res['checked_domains']} domains, {res['new_alerts']} new alerts.")
    return res


@app.post("/api/monitoring/alerts/{alert_id}/ack")
def api_ack_alert(alert_id: str, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    with get_db() as conn:
        conn.execute("UPDATE change_alerts SET acknowledged = 1 WHERE id = ?", (alert_id,))
    log_audit(actor.name, actor.role, "ALERT_ACKNOWLEDGED", alert_id, "Alert acknowledged by officer.")
    return {"id": alert_id, "acknowledged": True}


@app.get("/api/exports/alerts.{fmt}")
def api_export_alerts(fmt: str) -> Response:
    data = list_alerts_and_snapshots()["alerts"]
    if fmt == "xlsx":
        return Response(content=export_xlsx_bytes(data, "Monitoring_Alerts"), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="CYBERNEXUS_X_Alerts.xlsx"'})
    return Response(content=export_csv_bytes(data), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="CYBERNEXUS_X_Alerts.csv"'})


# ── Admin No-Code Rules, Categories, Weights & Blacklist Config ────────────

@app.get("/api/config")
def api_get_config() -> Dict[str, Any]:
    with get_db() as conn:
        cats = rows_to_dicts(conn.execute("SELECT * FROM custom_categories ORDER BY is_builtin DESC, name").fetchall())
        bls = rows_to_dicts(conn.execute("SELECT * FROM blacklist_sources ORDER BY name").fetchall())
        for b in bls:
            b["domains"] = safe_json_loads(b.pop("domains_json", "[]"), [])
            b["enabled"] = bool(b["enabled"])
    return {
        "rules": load_active_rules(),
        "categories": cats,
        "blacklist_sources": bls,
        "thresholds": get_thresholds(),
        "rule_version_hash": get_rule_version_hash(),
    }


@app.post("/api/config/rules")
def api_create_rule(req: RuleCreateRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    require_perm(actor, "edit_rules")
    rid = f"CR-{uuid.uuid4().hex[:6].upper()}"
    now = utc_now_iso()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO rules (id, rule_group, name, description, weight, keywords_json, enabled, is_builtin, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)",
            (rid, req.rule_group, req.name, req.description, req.weight, json.dumps(req.keywords), 1 if req.enabled else 0, now),
        )
    log_audit(actor.name, actor.role, "RULE_CREATED", rid, f"Added no-code rule '{req.name}' (group={req.rule_group}, weight={req.weight}).")
    return {"id": rid, "rule_version_hash": get_rule_version_hash()}


@app.patch("/api/config/rules/{rule_id}")
def api_update_rule(rule_id: str, req: RuleUpdateRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    require_perm(actor, "edit_rules")
    now = utc_now_iso()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM rules WHERE id = ?", (rule_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Rule not found")
        weight = req.weight if req.weight is not None else row["weight"]
        enabled = (1 if req.enabled else 0) if req.enabled is not None else row["enabled"]
        kws = json.dumps(req.keywords) if req.keywords is not None else row["keywords_json"]
        desc = req.description if req.description is not None else row["description"]
        conn.execute("UPDATE rules SET weight=?, enabled=?, keywords_json=?, description=?, updated_at=? WHERE id=?", (weight, enabled, kws, desc, now, rule_id))
    log_audit(actor.name, actor.role, "RULE_UPDATED", rule_id, f"weight={weight}, enabled={bool(enabled)}")
    return {"id": rule_id, "rule_version_hash": get_rule_version_hash()}


@app.post("/api/config/categories")
def api_create_category(req: CategoryCreateRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    require_perm(actor, "edit_rules")
    cid = f"CAT-{uuid.uuid4().hex[:5].upper()}"
    now = utc_now_iso()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO custom_categories (id, name, description, template_clause, is_builtin, created_at) VALUES (?, ?, ?, ?, 0, ?)",
            (cid, req.name, req.description or "", req.template_clause or f"Verified indicators of '{req.name}'.", now),
        )
    log_audit(actor.name, actor.role, "CATEGORY_CREATED", cid, f"Added custom fraud category '{req.name}'.")
    return {"id": cid, "name": req.name}


@app.post("/api/config/blacklists")
def api_create_blacklist(req: BlacklistSourceRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    require_perm(actor, "edit_rules")
    bid = f"BLS-{uuid.uuid4().hex[:5].upper()}"
    now = utc_now_iso()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO blacklist_sources (id, name, source_type, reliability, enabled, domains_json, last_updated) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (bid, req.name, req.source_type, req.reliability, 1 if req.enabled else 0, json.dumps(req.domains), now),
        )
    log_audit(actor.name, actor.role, "BLACKLIST_SOURCE_CREATED", bid, f"Added '{req.name}' ({len(req.domains)} domains).")
    return {"id": bid, "name": req.name}


@app.post("/api/config/thresholds")
def api_update_thresholds(req: ThresholdUpdateRequest, actor: Actor = Depends(get_actor)) -> Dict[str, Any]:
    require_perm(actor, "edit_rules")
    set_setting("risk_thresholds", json.dumps(req.model_dump()), utc_now_iso())
    log_audit(actor.name, actor.role, "THRESHOLDS_UPDATED", "risk_thresholds", json.dumps(req.model_dump()))
    return {"thresholds": req.model_dump(), "rule_version_hash": get_rule_version_hash()}


# ── Immutable Audit Logs & Sample Files ────────────────────────────────────

@app.get("/api/audit-logs")
def api_audit_logs(limit: int = Query(default=100)) -> List[Dict[str, Any]]:
    with get_db() as conn:
        return rows_to_dicts(conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall())


@app.get("/api/samples/{filename}")
def api_download_sample(filename: str) -> Response:
    safe_name = Path(filename).name
    p = SAMPLE_DIR / safe_name
    if not p.exists():
        raise HTTPException(status_code=404, detail="Sample file not found")
    return FileResponse(str(p), filename=safe_name)


# ── Serve Built React Frontend (Production / Render Single-Service Mode) ───

FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str) -> Response:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and FRONTEND_DIST.resolve() in candidate.parents:
            return FileResponse(str(candidate))
        index_file = FRONTEND_DIST / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        raise HTTPException(status_code=404, detail="Frontend build not found")
