# CYBERNEXUS X — Agentic AI for Cyber Patrolling & Digital Intelligence

> **Live Website (Render):** [https://cybernexus-x-jv8z.onrender.com](https://cybernexus-x-jv8z.onrender.com) 

> **One complaint. Multiple digital clues. A connected intelligence network.**

Compliance-first, locally deployable cybercrime investigation platform built in alignment with the **Hackathon Requirement Document** (`a`–`p`, Section C 24-field output, Section D key conditions).

## Quick Start (Local Dual-Mode — Windows)

1. **Start Backend (FastAPI + SQLite WAL + NetworkX + Seed Data):**
   ```powershell
   cd C:\Users\OMEN\.gemini\antigravity\scratch\CYBERNEXUS_X\backend
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
   On first startup, CYBERNEXUS X automatically seeds:
   - **12 synthetic NCRP complaints** (including Hinglish narratives) across **4 fraud clusters** + 1 benign control case (`sbi.co.in`)
   - **10 analyzed websites** with risk profiles, payment red flags, redirects & synthetic sandbox screenshots
   - **7 social profiles** with explicit `ACCESS_BASIS` provenance tags
   - **20 provenance-tagged graph relationships** across all **5 relationship types**
   - **Real synthetic UPI QR PNGs** (in `sample_data/sample_upi_qr.png`)
   - **Ready-to-upload NCRP CSV** (`sample_data/ncrp_sample_batch.csv`)
   - **Pre-generated Draft Section 79(3)(b) notice** (`DOCX` + `PDF`)

2. **Install & Start Frontend (React + Tailwind CSS + React Flow + Recharts):**
   ```powershell
   cd C:\Users\OMEN\.gemini\antigravity\scratch\CYBERNEXUS_X\frontend
   npm.cmd install
   npm.cmd run dev
   ```
   Open **http://localhost:5173** in your browser.

   *(Or double-click `start_local.bat` after running `npm.cmd install` once.)*

3. **Deploy to Render (Single Free Web Service via `render.yaml`):**
   - Open https://dashboard.render.com → **New + → Blueprint** (or **Web Service**).
   - Connect this GitHub repository and click **Apply / Deploy**.
   - Build command: `pip install -r backend/requirements.txt && cd frontend && npm ci && npm run build`
   - Start command: `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`
   - FastAPI serves both `/api/*` and the built React dashboard from `frontend/dist` on a single public HTTPS URL.

4. **Optional Full Stack (PostgreSQL + Neo4j + Ollama):**
   ```powershell
   docker compose up -d
   ```

## Included 8 Screens
1. **Command Centre** — KPIs, Local-Only/Live-Passive health bar, charts, pending human verification queue, drift alerts
2. **Complaint Explorer** — XLSX/CSV upload, Hinglish/English extraction, lawful disclosure importer, 6-agent runner
3. **Social Identity Explorer** — Public-scope-only cross-platform profiles with access-basis badges
4. **Fraud Intelligence Graph** — Interactive React Flow network with 5 typed edges & 3-Question Provenance Drawer
5. **Evidence Vault** — Passive QR-to-UPI decoder, SHA-256 verification, live tamper simulator, append-only chain of custody
6. **Reports & Notices** — 24-field consolidated CSV/XLSX/JSON exports, human verification override, Draft Section 79(3)(b) `DOCX`/`PDF` generator
7. **Monitoring & Alerts** — All 11 drift vectors, re-check trigger, drift simulator demo, CSV/XLSX alert export
8. **Rules & Audit** — No-code rule/category/weight/blacklist management (Approving Officer role) + immutable audit ledger


## Project Deliverables
- [Project Brief (PDF)](deliverables/CYBERNEXUS_X_Project_Brief.pdf)
- [SIH Presentation Deck (PPTX)](deliverables/CYBERNEXUS_X_SIH_Presentation.pptx)

## Deployment Mode Note
Render runs the zero-cost **SQLite + NetworkX** dual-mode fallback so anyone can open the live dashboard immediately. `docker-compose.yml` is optional for self-hosting PostgreSQL + Neo4j + Ollama.
