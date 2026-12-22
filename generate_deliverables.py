from __future__ import annotations

import textwrap
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "deliverables"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def generate_pdf_brief() -> Path:
    pdf_path = OUT_DIR / "CYBERNEXUS_X_Project_Brief.pdf"
    title = "CYBERNEXUS X - Project Brief (SIH Hackathon Submission)"
    sections = [
        ("1. INTRODUCTION", [
            "CYBERNEXUS X is a compliance-first, locally deployable Agentic AI platform",
            "for Cyber Patrolling and Cross-Platform Digital Intelligence.",
            "Tagline: One complaint. Multiple digital clues. A connected intelligence network.",
        ]),
        ("2. PROBLEM STATEMENT", [
            "Cyber Crime Wings manually read thousands of NCRP complaints where critical clues",
            "(URLs, domains, Telegram/WhatsApp/Instagram handles, emails, phones, UPIs/QR)",
            "are buried inside unstructured Crime Additional Information & Suspect Details fields.",
            "Manual correlation is slow, siloed, inconsistent, and delays Section 79(3)(b) notices.",
        ]),
        ("3. PROPOSED SOLUTION", [
            "- 8 integrated modules covering NCRP ingestion, indicator extraction, passive web &",
            "  payment inspection, fraud graph discovery, evidence vault & Sec 79(3)(b) notices.",
            "- 6 controlled AI agents (Complaint, Extraction, Intelligence, Correlation, Evidence,",
            "  Reporting) with mandatory Human Verification Gate.",
            "- 3-Question Provenance Engine: Why related? What evidence/hash? What is missing?",
            "- Honest Offline/Air-Gap mode: marks EXTERNAL_UNAVAILABLE instead of fabricating data.",
        ]),
        ("4. TECHNICAL STACK & ARCHITECTURE", [
            "Frontend: React 18, TypeScript, Tailwind CSS, React Flow, Recharts.",
            "Backend: FastAPI, Pydantic, 4-Role RBAC, immutable SQLite/PostgreSQL audit ledger.",
            "AI & Extraction: Ollama (local LLM), Regex + Hinglish/English NLP, homoglyph matcher.",
            "Passive Inspection: Read-only DNS/TLS/HTTP inspection, QR-to-UPI decode, dHash clones.",
            "Graph & Evidence: NetworkX/Neo4j multi-hop correlation + SHA-256 chain of custody.",
            "Exports: 24-field CSV/XLSX/JSON + watermarked DRAFT Section 79(3)(b) DOCX & PDF.",
        ]),
        ("5. IMPACT & BENEFITS", [
            "- Cuts repetitive manual triage & notice-drafting effort significantly per NCRP batch.",
            "- Reveals cross-complaint fraud clusters (shared IPs, gateways, UPIs, cloned templates).",
            "- Preserves court-ready electronic evidence with SHA-256 tamper detection.",
            "- INR 0 recurring API cost; sensitive citizen complaints stay 100% on-premise.",
        ]),
        ("6. FEASIBILITY & VIABILITY", [
            "Technical: High - built on mature open-source stack with dual-mode local fallback.",
            "Operational: High - matches exact NCRP daily XLSX/CSV workflow with no-code rule config.",
            "Legal: Very High - zero login bypasses, zero real payments, human sign-off required.",
            "Viability: Deployable on a single workstation; extensible to BFSI/CERT-In editions.",
        ]),
        ("7. TECHNICAL APPROACH", [
            "Ingest NCRP XLSX/CSV -> Multi-Method Extraction -> Local/Passive Enrichment ->",
            "Typed Graph Correlation (5 edge classes) -> Weighted Risk Scoring (16 payment flags,",
            "4 groups, dynamic offline denominator) -> SHA-256 Evidence Vault -> Human Gate ->",
            "Draft Section 79(3)(b) DOCX/PDF Notice & Periodic 11-Vector Drift Monitoring.",
        ]),
    ]

    try:
        from reportlab.lib.colors import HexColor
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas

        c = canvas.Canvas(str(pdf_path), pagesize=A4)
        w, h = A4
        c.setFillColor(HexColor("#08111E"))
        c.rect(0, h - 84, w, 84, fill=1, stroke=0)
        c.setFillColor(HexColor("#38BDF8"))
        c.setFont("Helvetica-Bold", 18)
        c.drawString(40, h - 42, "CYBERNEXUS X")
        c.setFillColor(HexColor("#E2E8F0"))
        c.setFont("Helvetica", 10)
        c.drawString(40, h - 62, "Agentic AI for Cyber Patrolling & Cross-Platform Digital Intelligence  |  Project Brief")

        y = h - 115
        for heading, lines in sections:
            if y < 95:
                c.showPage()
                y = h - 55
            c.setFillColor(HexColor("#0F172A"))
            c.setFont("Helvetica-Bold", 11)
            c.drawString(40, y, heading)
            c.setStrokeColor(HexColor("#38BDF8"))
            c.line(40, y - 4, w - 40, y - 4)
            y -= 20
            c.setFillColor(HexColor("#334155"))
            c.setFont("Helvetica", 9.5)
            for ln in lines:
                for wl in textwrap.wrap(ln, 92):
                    c.drawString(46, y, wl)
                    y -= 13
            y -= 10

        c.setFillColor(HexColor("#64748B"))
        c.setFont("Helvetica", 8)
        c.drawString(40, 28, "CYBERNEXUS X  |  Local-First  |  Compliance-First  |  Human-in-the-Loop  |  Local Demo: http://127.0.0.1:5173")
        c.save()
        return pdf_path
    except Exception:
        # Pure-Python minimal PDF fallback
        lines = [title, "=" * 72, ""]
        for heading, body in sections:
            lines.append(heading)
            lines.extend(body)
            lines.append("")
        def esc(s: str) -> str:
            return s.encode("latin-1", "replace").decode("latin-1").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        content_lines = ["BT", "/F1 9 Tf", "40 760 Td", "13 TL"]
        for ln in lines[:52]:
            content_lines.append(f"({esc(ln)}) Tj T*")
        content_lines.append("ET")
        stream = "\n".join(content_lines).encode("latin-1", "replace")
        objs = [
            b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj",
            b"2 0 obj << /Type /Pages /Kids [5 0 R] /Count 1 >> endobj",
            b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj",
            f"4 0 obj << /Length {len(stream)} >> stream\n".encode() + stream + b"\nendstream endobj",
            b"5 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents 4 0 R >> endobj",
        ]
        out = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for o in objs:
            offsets.append(len(out))
            out.extend(o + b"\n")
        xref = len(out)
        out.extend(f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode())
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode())
        out.extend(f"trailer << /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
        pdf_path.write_bytes(bytes(out))
        return pdf_path


def generate_sih_pptx() -> Path | None:
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.util import Inches, Pt
    except Exception:
        return None

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    NAVY = RGBColor(8, 17, 30)
    CARD = RGBColor(16, 32, 54)
    SKY = RGBColor(56, 189, 248)
    WHITE = RGBColor(241, 245, 249)
    MUTED = RGBColor(148, 163, 184)
    INDIGO = RGBColor(129, 140, 248)

    def add_bg(slide):
        bg = slide.background
        fill = bg.fill
        fill.solid()
        fill.fore_color.rgb = NAVY

    def add_header(slide, num: str, title: str):
        bar = slide.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.333), Inches(0.12))
        bar.fill.solid()
        bar.fill.fore_color.rgb = SKY
        bar.line.fill.background()

        tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12), Inches(0.9))
        tf = tb.text_frame
        p0 = tf.paragraphs[0]
        r0 = p0.add_run()
        r0.text = f"SLIDE {num}  •  CYBERNEXUS X  (SIH OFFICIAL FORMAT)"
        r0.font.size = Pt(11)
        r0.font.bold = True
        r0.font.color.rgb = SKY
        p1 = tf.add_paragraph()
        r1 = p1.add_run()
        r1.text = title
        r1.font.size = Pt(30)
        r1.font.bold = True
        r1.font.color.rgb = WHITE

    def add_bullets(slide, items, left=0.7, top=1.55, width=11.9, height=5.3):
        card = slide.shapes.add_shape(5, Inches(left), Inches(top), Inches(width), Inches(height))
        card.fill.solid()
        card.fill.fore_color.rgb = CARD
        card.line.color.rgb = RGBColor(30, 53, 84)
        tf = card.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.4)
        tf.margin_right = Inches(0.4)
        tf.margin_top = Inches(0.35)
        for i, (head, body) in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(16)
            rh = p.add_run()
            rh.text = f"▸  {head}:  "
            rh.font.size = Pt(17)
            rh.font.bold = True
            rh.font.color.rgb = SKY
            rb = p.add_run()
            rb.text = body
            rb.font.size = Pt(16)
            rb.font.color.rgb = WHITE

    slides_content = [
        ("1", "1. Introduction", [
            ("Project Title", "CYBERNEXUS X — Agentic AI for Cyber Patrolling & Cross-Platform Digital Intelligence."),
            ("Tagline", "One complaint. Multiple digital clues. A connected intelligence network."),
            ("Mission", "A compliance-first, locally deployable digital intelligence platform designed for Cyber Crime Wings to accelerate NCRP complaint investigation."),
            ("Core Pillars", "Cross-Platform Identity Intelligence • Fraud Infrastructure Correlation • Verifiable SHA-256 Evidence Preservation."),
        ]),
        ("2", "2. Problem Statement", [
            ("Manual Bottleneck", "Officers manually read thousands of daily NCRP XLSX/CSV complaints to extract URLs, domains, Telegram/WhatsApp/Instagram handles, emails, phones & UPI IDs."),
            ("Fragmented Clues", "Coordinated fraud campaigns reuse IPs, gateways, QR codes & cloned templates across siloed complaints — missed during row-by-row review."),
            ("Delayed Action", "Evidence capture, redirect tracing, payment risk checks & Section 79(3)(b) notice drafting take hours per batch while scam domains keep rotating."),
            ("Trust & Privacy Gap", "Cloud AI tools cannot safely receive sensitive citizen complaints or guarantee zero hallucination during offline/air-gapped operations."),
        ]),
        ("3", "3. Proposed Solution", [
            ("8 Integrated Modules", "NCRP Ingestion, Indicator Extraction, Social Intelligence, Passive Web Inspection, Payment Risk (16 flags), Fraud Graph, Evidence Vault & Reporting."),
            ("6 Controlled Agents", "Complaint → Extraction → Intelligence → Correlation → Evidence → Reporting, paused at a mandatory Human Verification Gate."),
            ("3-Question Provenance", "Every graph link answers: (1) Why related? (2) What SHA-256 evidence backs it? (3) What information is missing / limitations?"),
            ("Draft Notices & Rules", "Generates watermarked DRAFT Section 79(3)(b) notices (DOCX & PDF) with no-code Admin configuration for rules, weights & categories."),
        ]),
        ("4", "4. Technical Architecture & Stack", [
            ("Frontend & Graph", "React 18 + TypeScript + Tailwind CSS + React Flow (interactive 5-edge network) + Recharts analytics."),
            ("Backend & Security", "FastAPI + Pydantic + 4-Role RBAC (Analyst / Senior Investigator / Approving Officer / Auditor) + immutable audit ledger."),
            ("AI, NLP & CV", "Local Ollama LLM + English/Hinglish Regex/NLP + homoglyph detector + OpenCV/metadata QR-to-UPI decoder + dHash clone matching."),
            ("Data & Evidence", "Dual-mode SQLite/PostgreSQL + NetworkX/Neo4j + SHA-256 tamper-evident vault + Docker Compose for single-station deployment."),
        ]),
        ("5", "5. Impact & Benefits", [
            ("Faster Triage", "Automates daily indicator extraction, cross-complaint linking, risk scoring & notice drafting for Cyber Patrolling units."),
            ("Network Disruption", "Exposes shared infrastructure (IP, nameservers, unverified payment gateways, rotated UPIs) across multiple NCRP complaints."),
            ("Court-Ready Integrity", "Every screenshot, QR decode & disclosure upload carries UTC timestamp, source basis & live-verifiable SHA-256 digest."),
            ("Zero Vendor Lock-In", "INR 0 recurring cloud/API cost — 100% open-source, on-premise, and safe for sensitive law-enforcement data."),
        ]),
        ("6", "6. Feasibility & Viability", [
            ("Technical Feasibility", "HIGH — Proven open-source stack with dual-mode local fallback; runs smoothly on a single workstation."),
            ("Operational Feasibility", "HIGH — Mirrors existing NCRP XLSX/CSV workflow; no-code Admin panel lets officers add rules/categories without coding."),
            ("Legal Compliance", "VERY HIGH — Zero private-account scraping, zero real payments, zero auto-blocking; lawful disclosure import workflow built in."),
            ("Scalability & Viability", "Phased rollout: Station MVP → Cyber Crime Wing Pilot (air-gapped) → Multi-Unit Federation & BFSI/CERT-In editions."),
        ]),
        ("7", "7. Technical Approach", [
            ("Pipeline Flow", "NCRP XLSX/CSV Upload → Multi-Method Extraction → Honest Passive/Offline Enrichment → Typed Graph Correlation."),
            ("Scoring Engine", "Configurable 4-group weighted risk score (Domain/Infra, Content, 16 Payment Flags, Correlation) with dynamic offline denominator."),
            ("Human-in-the-Loop", "Officers verify/override classifications & confirm individual red flags before exporting 24-field reports or DRAFT Sec 79(3)(b) notices."),
            ("Continuous Monitoring", "Tracks 11 drift vectors (IP, DNS, hosting, registrar, SSL, content, gateway, UPI, related domains, blacklist, uptime) with CSV/XLSX alerts."),
        ]),
    ]

    for num, title, items in slides_content:
        slide = prs.slides.add_slide(blank)
        add_bg(slide)
        add_header(slide, num, title)
        add_bullets(slide, items)

    pptx_path = OUT_DIR / "CYBERNEXUS_X_SIH_Presentation.pptx"
    prs.save(str(pptx_path))
    return pptx_path


if __name__ == "__main__":
    pdf_p = generate_pdf_brief()
    print("PDF_GENERATED:", pdf_p)
    pptx_p = generate_sih_pptx()
    print("PPTX_GENERATED:", pptx_p if pptx_p else "MISSING_PYTHON_PPTX")
