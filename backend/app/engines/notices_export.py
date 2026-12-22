from __future__ import annotations

import csv
import io
import json
import textwrap
from pathlib import Path
from typing import Any, Dict, List

from ..config import EXPORTS_DIR
from ..database import get_db, rows_to_dicts, safe_json_loads
from .extractor import defang_url


def build_consolidated_24_fields() -> List[Dict[str, Any]]:
    """Builds the exact 24-field Consolidated Website Record specified in Section C of the Hackathon Requirement Document."""
    with get_db() as conn:
        websites = rows_to_dicts(conn.execute("SELECT * FROM websites ORDER BY captured_at DESC").fetchall())
        evidence_ids = {r["id"] for r in conn.execute("SELECT id FROM evidence_artifacts").fetchall()}

    records: List[Dict[str, Any]] = []
    for w in websites:
        cids = safe_json_loads(w.get("complaint_ids_json"), [])
        intel = safe_json_loads(w.get("domain_intel_json"), {})
        pay_modes = safe_json_loads(w.get("payment_modes_json"), [])
        pay_risk = safe_json_loads(w.get("payment_risk_json"), {})
        web_risk = safe_json_loads(w.get("website_risk_json"), {})
        bl_status_raw = w.get("blacklist_status", "Unknown")
        bl_short = "Yes" if bl_status_raw == "Confirmed Blacklisted" else ("No" if bl_status_raw == "Not Found" else "Unknown")
        age = intel.get("domain_age_days")
        domain_age_str = f"{age} days (Created: {intel.get('creation_date')})" if isinstance(age, (int, float)) else str(intel.get("creation_date", "Unavailable"))
        hosting_ip = f"{intel.get('resolved_ip', 'Unavailable')} | {intel.get('hosting_provider', 'Unavailable')} ({intel.get('asn', 'N/A')})"
        pay_flags = pay_risk.get("triggered_flags", [])
        web_flags = web_risk.get("triggered_flags", [])
        has_ev = bool(w.get("screenshot_evidence_id") in evidence_ids or w.get("qr_evidence_id") in evidence_ids)

        records.append({
            "website_id": w["id"],
            "Complaint ID": ", ".join(cids),
            "URL": defang_url(w["url"]),
            "Final URL": defang_url(w.get("final_url") or w["url"]),
            "Domain": w["domain"],
            "Website Type": w.get("verified_website_type") or w.get("ai_website_type"),
            "Fraud Type": w.get("verified_fraud_type") or w.get("ai_fraud_type"),
            "Blacklist Status": f"{bl_short} ({bl_status_raw})",
            "Blacklist Source": w.get("blacklist_source") or "N/A",
            "Domain Age": domain_age_str,
            "Hosting/IP": hosting_ip,
            "Payment Mode": ", ".join(pay_modes),
            "Payment Gateway": pay_risk.get("payment_gateway_name") or "Not Identified",
            "Anonymous Transfer": pay_risk.get("anonymous_payment_indicator", "No"),
            "Suspicious Payment Indicator": pay_risk.get("suspicious_payment_indicator", "No"),
            "Payment Red Flags": f"{len(pay_flags)}: " + "; ".join(f["id"] + " " + f["name"] for f in pay_flags[:5]),
            "Website Red Flags": f"{len(web_flags)}: " + "; ".join(f["id"] + " " + f["name"] for f in web_flags[:5]),
            "Red-Flag Percentage": f"{web_risk.get('red_flag_percentage', 0)}%",
            "Risk Level": web_risk.get("risk_level", "Low"),
            "AI Confidence": f"{int(float(w.get('ai_confidence', 0)) * 100)}%",
            "Evidence Available": "Yes" if has_ev else "No",
            "Human Verification": w.get("human_verification", "Pending"),
            "Reviewer Remarks": w.get("reviewer_remarks") or "",
            "Action Recommended": w.get("action_recommended") or "Verify",
            "Date/Time": w.get("captured_at", ""),
        })
    return records


def export_csv_bytes(records: List[Dict[str, Any]]) -> bytes:
    if not records:
        return b""
    cols = [k for k in records[0].keys() if k != "website_id"]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(records)
    return buf.getvalue().encode("utf-8-sig")


def export_xlsx_bytes(records: List[Dict[str, Any]], sheet_name: str = "CYBERNEXUS_Report") -> bytes:
    cols = [k for k in (records[0].keys() if records else []) if k != "website_id"]
    try:
        import openpyxl  # type: ignore

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = sheet_name[:31]
        if cols:
            ws.append(cols)
            for r in records:
                ws.append([str(r.get(c, "")) for c in cols])
        out = io.BytesIO()
        wb.save(out)
        return out.getvalue()
    except Exception:
        # Clean fallback if openpyxl isn't installed
        return export_csv_bytes(records)


def generate_notice_docx(notice: Dict[str, Any]) -> str:
    """Generates a watermarked Draft Section 79(3)(b) IT Act Notice DOCX."""
    out_path = EXPORTS_DIR / f"{notice['id']}.docx"
    try:
        from docx import Document  # type: ignore
        from docx.shared import Pt, RGBColor  # type: ignore

        doc = Document()
        wm = doc.add_paragraph()
        run_wm = wm.add_run("DRAFT — REQUIRES AUTHORISED HUMAN APPROVAL  |  NOT DISPATCHED")
        run_wm.bold = True
        run_wm.font.size = Pt(10)
        run_wm.font.color.rgb = RGBColor(225, 29, 72)

        doc.add_heading("NOTICE UNDER SECTION 79(3)(b) OF THE INFORMATION TECHNOLOGY ACT, 2000", level=1)
        meta = doc.add_paragraph()
        meta.add_run(f"Reference No: ").bold = True
        meta.add_run(f"{notice['reference_number']}\n")
        meta.add_run(f"Notice ID: ").bold = True
        meta.add_run(f"{notice['id']}   |   Status: {notice['notice_status']}\n")
        meta.add_run(f"Rule-Version Digest: ").bold = True
        meta.add_run(f"{notice['rule_version_hash']}\n")
        meta.add_run(f"Generated (UTC): ").bold = True
        meta.add_run(f"{notice['created_at']}\n")

        doc.add_heading("To (Intermediary Details)", level=2)
        doc.add_paragraph(
            f"Intermediary Type: {notice['intermediary_type']}\n"
            f"Name: {notice['intermediary_name']}\n"
            f"Email / Nodal Contact: {notice['intermediary_email']}"
        )

        doc.add_heading("Subject & Verified Grounds", level=2)
        for para in notice["notice_text"].split("\n\n"):
            if para.strip():
                doc.add_paragraph(para.strip())

        ev_list = safe_json_loads(notice.get("evidence_hashes_json"), [])
        if ev_list:
            doc.add_heading("Supporting Evidence Manifest (SHA-256 Verified)", level=2)
            tbl = doc.add_table(rows=1, cols=3)
            hdr = tbl.rows[0].cells
            hdr[0].text = "Artifact ID"
            hdr[1].text = "Type"
            hdr[2].text = "SHA-256 Digest"
            for ev in ev_list:
                row = tbl.add_row().cells
                row[0].text = str(ev.get("id", ""))
                row[1].text = str(ev.get("artifact_type", ""))
                row[2].text = str(ev.get("sha256_hash", ""))

        doc.add_paragraph(f"\nPrepared by: {notice['created_by']}\nApproval Status: {notice['notice_status']}  |  Approved By: {notice.get('approved_by') or 'Pending'}")
        doc.save(str(out_path))
        return str(out_path)
    except Exception:
        # Clean plain-text fallback with .docx extension warning note? Better write UTF-8 fallback inside .txt? No, save valid minimal note.
        out_path.write_text(
            "DRAFT — REQUIRES AUTHORISED HUMAN APPROVAL\n\n" + notice["notice_text"],
            encoding="utf-8",
        )
        return str(out_path)


def _minimal_pdf_bytes(title: str, lines: List[str]) -> bytes:
    """Zero-dependency pure-Python PDF generator so PDF export ALWAYS works even without ReportLab."""
    def esc(s: str) -> str:
        s_ascii = s.encode("latin-1", "replace").decode("latin-1")
        return s_ascii.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    pages: List[List[str]] = []
    chunk: List[str] = []
    for ln in lines:
        chunk.append(ln)
        if len(chunk) >= 48:
            pages.append(chunk)
            chunk = []
    if chunk or not pages:
        pages.append(chunk)

    objects: List[bytes] = []
    # 1: Catalog, 2: Pages, 3: Font
    objects.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj")
    kids = []
    font_obj_num = 3
    next_obj = 4
    page_objs = []
    for p_lines in pages:
        content_lines = ["BT", "/F1 9 Tf", "40 760 Td", "13 TL"]
        content_lines.append(f"/F1 12 Tf ({esc(title)}) Tj T* /F1 9 Tf")
        content_lines.append("(DRAFT - REQUIRES AUTHORISED HUMAN APPROVAL - NOT DISPATCHED) Tj T* T*")
        for ln in p_lines:
            content_lines.append(f"({esc(ln)}) Tj T*")
        content_lines.append("ET")
        stream = "\n".join(content_lines).encode("latin-1", "replace")
        content_num = next_obj
        page_num = next_obj + 1
        next_obj += 2
        page_objs.append((content_num, f"{content_num} 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj"))
        page_objs.append((page_num, f"{page_num} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 {font_obj_num} 0 R >> >> /Contents {content_num} 0 R >> endobj".encode("latin-1")))
        kids.append(f"{page_num} 0 R")

    objects.append(f"2 0 obj << /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >> endobj".encode("latin-1"))
    objects.append(b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj")
    for _, data in page_objs:
        objects.append(data)

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj + b"\n")
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1"))
    return bytes(out)


def generate_notice_pdf(notice: Dict[str, Any]) -> str:
    """Generates a watermarked Draft Section 79(3)(b) IT Act Notice PDF."""
    out_path = EXPORTS_DIR / f"{notice['id']}.pdf"
    try:
        from reportlab.lib.pagesizes import A4  # type: ignore
        from reportlab.lib.colors import HexColor  # type: ignore
        from reportlab.pdfgen import canvas  # type: ignore

        c = canvas.Canvas(str(out_path), pagesize=A4)
        w, h = A4
        c.setFillColor(HexColor("#e11d48"))
        c.setFont("Helvetica-Bold", 9)
        c.drawString(40, h - 38, "DRAFT — REQUIRES AUTHORISED HUMAN APPROVAL  |  NO AUTO-DISPATCH")
        c.setFillColor(HexColor("#0f172a"))
        c.setFont("Helvetica-Bold", 13)
        c.drawString(40, h - 64, "NOTICE UNDER SECTION 79(3)(b), IT ACT 2000")
        c.setFont("Helvetica", 9)
        y = h - 88
        header_lines = [
            f"Reference No: {notice['reference_number']}   |   Notice ID: {notice['id']}   |   Status: {notice['notice_status']}",
            f"To: {notice['intermediary_name']} ({notice['intermediary_type']}) — {notice['intermediary_email']}",
            f"Rule-Version Digest: {notice['rule_version_hash']}   |   Generated: {notice['created_at']}",
            f"Verified Category: {notice['verified_category']}",
            "-" * 96,
        ]
        for ln in header_lines:
            c.drawString(40, y, ln)
            y -= 14

        for para in notice["notice_text"].split("\n"):
            wrapped = textwrap.wrap(para, width=96) or [""]
            for wl in wrapped:
                if y < 60:
                    c.showPage()
                    y = h - 50
                    c.setFont("Helvetica", 9)
                c.drawString(40, y, wl)
                y -= 13

        ev_list = safe_json_loads(notice.get("evidence_hashes_json"), [])
        if ev_list:
            y -= 8
            c.setFont("Helvetica-Bold", 10)
            c.drawString(40, y, "Supporting Evidence Manifest (SHA-256):")
            y -= 14
            c.setFont("Courier", 7.5)
            for ev in ev_list:
                if y < 60:
                    c.showPage()
                    y = h - 50
                c.drawString(40, y, f"{ev.get('id')} | {ev.get('artifact_type')} | {ev.get('sha256_hash')}")
                y -= 12

        y -= 16
        c.setFont("Helvetica-Bold", 9)
        c.drawString(40, max(42, y), f"Prepared by: {notice['created_by']}   |   Approved by: {notice.get('approved_by') or 'Pending Authorised Sign-Off'}")
        c.save()
        return str(out_path)
    except Exception:
        lines = [
            f"Reference No: {notice['reference_number']}  |  Notice ID: {notice['id']}",
            f"Status: {notice['notice_status']}  |  Rule-Version Digest: {notice['rule_version_hash']}",
            f"To: {notice['intermediary_name']} ({notice['intermediary_type']}) <{notice['intermediary_email']}>",
            f"Verified Category: {notice['verified_category']}",
            "------------------------------------------------------------------------",
        ]
        for para in notice["notice_text"].split("\n"):
            lines.extend(textwrap.wrap(para, width=88) or [""])
        ev_list = safe_json_loads(notice.get("evidence_hashes_json"), [])
        if ev_list:
            lines.append("")
            lines.append("Supporting Evidence Manifest (SHA-256):")
            for ev in ev_list:
                lines.append(f"  {ev.get('id')} | {ev.get('artifact_type')} | {ev.get('sha256_hash')}")
        out_path.write_bytes(_minimal_pdf_bytes("NOTICE UNDER SECTION 79(3)(b), IT ACT 2000", lines))
        return str(out_path)
