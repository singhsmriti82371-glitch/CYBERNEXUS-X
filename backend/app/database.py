from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional

from .config import DB_PATH

_LOCK = threading.RLock()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    with _LOCK:
        conn = _connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_db() -> None:
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS complaints (
                id TEXT PRIMARY KEY,
                complaint_date TEXT,
                state_district TEXT,
                reported_category TEXT,
                claimed_loss REAL DEFAULT 0,
                crime_additional_info TEXT NOT NULL,
                suspect_details TEXT DEFAULT '',
                ai_summary TEXT DEFAULT '',
                ai_fraud_type TEXT DEFAULT '',
                ai_confidence REAL DEFAULT 0,
                cluster_id TEXT,
                access_basis TEXT DEFAULT 'NCRP_COMPLAINT',
                source_file TEXT DEFAULT '',
                ingested_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS indicators (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                value TEXT NOT NULL,
                canonical_value TEXT NOT NULL,
                defanged_value TEXT DEFAULT '',
                access_basis TEXT DEFAULT 'NCRP_COMPLAINT',
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                occurrence_count INTEGER DEFAULT 1,
                cluster_id TEXT,
                metadata_json TEXT DEFAULT '{}',
                UNIQUE(type, canonical_value)
            );

            CREATE TABLE IF NOT EXISTS complaint_indicators (
                complaint_id TEXT NOT NULL,
                indicator_id TEXT NOT NULL,
                snippet TEXT DEFAULT '',
                source_field TEXT DEFAULT 'crime_additional_info',
                PRIMARY KEY (complaint_id, indicator_id, source_field)
            );

            CREATE TABLE IF NOT EXISTS websites (
                id TEXT PRIMARY KEY,
                complaint_ids_json TEXT DEFAULT '[]',
                url TEXT NOT NULL,
                final_url TEXT DEFAULT '',
                domain TEXT NOT NULL,
                domain_status TEXT DEFAULT 'New',
                access_status TEXT DEFAULT 'Accessible',
                http_status INTEGER,
                redirect_chain_json TEXT DEFAULT '[]',
                page_title TEXT DEFAULT '',
                visible_text TEXT DEFAULT '',
                html_metadata_json TEXT DEFAULT '{}',
                page_elements_json TEXT DEFAULT '{}',
                domain_intel_json TEXT DEFAULT '{}',
                blacklist_status TEXT DEFAULT 'Unknown',
                blacklist_source TEXT DEFAULT '',
                blacklist_details_json TEXT DEFAULT '{}',
                enrichment_mode TEXT DEFAULT 'LOCAL_ONLY',
                lookalike_json TEXT DEFAULT '{}',
                payment_modes_json TEXT DEFAULT '[]',
                payment_details_json TEXT DEFAULT '{}',
                payment_risk_json TEXT DEFAULT '{}',
                website_risk_json TEXT DEFAULT '{}',
                ai_website_type TEXT DEFAULT 'Suspicious website – category undetermined',
                ai_fraud_type TEXT DEFAULT 'Other cyber-fraud website',
                ai_confidence REAL DEFAULT 0,
                ai_rationale TEXT DEFAULT '',
                verified_website_type TEXT,
                verified_fraud_type TEXT,
                human_verification TEXT DEFAULT 'Pending',
                confirmed_red_flags_json TEXT DEFAULT '[]',
                reviewer_remarks TEXT DEFAULT '',
                verified_by TEXT,
                verified_at TEXT,
                action_recommended TEXT DEFAULT 'Verify',
                screenshot_evidence_id TEXT,
                qr_evidence_id TEXT,
                captured_at TEXT NOT NULL,
                cluster_id TEXT
            );

            CREATE TABLE IF NOT EXISTS social_profiles (
                id TEXT PRIMARY KEY,
                platform TEXT NOT NULL,
                handle TEXT NOT NULL,
                profile_url TEXT DEFAULT '',
                display_name TEXT DEFAULT '',
                bio_public TEXT DEFAULT '',
                linked_urls_json TEXT DEFAULT '[]',
                access_basis TEXT DEFAULT 'NCRP_COMPLAINT',
                availability_status TEXT DEFAULT 'Reported',
                complaint_ids_json TEXT DEFAULT '[]',
                cluster_id TEXT,
                notes TEXT DEFAULT '',
                first_seen TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS relationships (
                id TEXT PRIMARY KEY,
                source_node_id TEXT NOT NULL,
                target_node_id TEXT NOT NULL,
                source_label TEXT NOT NULL,
                target_label TEXT NOT NULL,
                source_type TEXT NOT NULL,
                target_type TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                access_basis TEXT NOT NULL,
                confidence INTEGER DEFAULT 50,
                why_related TEXT NOT NULL,
                evidence_refs_json TEXT DEFAULT '[]',
                limitations TEXT NOT NULL,
                verification_status TEXT DEFAULT 'Pending',
                attribution_asserted INTEGER DEFAULT 0,
                officer_remarks TEXT DEFAULT '',
                verified_by TEXT,
                verified_at TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS evidence_artifacts (
                id TEXT PRIMARY KEY,
                artifact_type TEXT NOT NULL,
                title TEXT NOT NULL,
                case_ref TEXT DEFAULT '',
                related_website_id TEXT,
                related_indicator TEXT DEFAULT '',
                access_basis TEXT DEFAULT 'PUBLIC_WEB',
                source_method TEXT NOT NULL,
                file_path TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_size INTEGER DEFAULT 0,
                sha256_hash TEXT NOT NULL,
                perceptual_hash TEXT DEFAULT '',
                metadata_json TEXT DEFAULT '{}',
                captured_by TEXT DEFAULT 'Evidence Agent',
                captured_at TEXT NOT NULL,
                is_tampered_demo INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS chain_of_custody (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                artifact_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                actor TEXT NOT NULL,
                role TEXT NOT NULL,
                recorded_hash TEXT NOT NULL,
                computed_hash TEXT NOT NULL,
                integrity_status TEXT NOT NULL,
                details TEXT DEFAULT '',
                timestamp_utc TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS monitoring_snapshots (
                id TEXT PRIMARY KEY,
                website_id TEXT NOT NULL,
                domain TEXT NOT NULL,
                snapshot_json TEXT NOT NULL,
                drift_detected INTEGER DEFAULT 0,
                captured_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS change_alerts (
                id TEXT PRIMARY KEY,
                website_id TEXT NOT NULL,
                domain TEXT NOT NULL,
                change_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                previous_value TEXT DEFAULT '',
                new_value TEXT DEFAULT '',
                summary TEXT NOT NULL,
                acknowledged INTEGER DEFAULT 0,
                detected_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS draft_notices (
                id TEXT PRIMARY KEY,
                reference_number TEXT NOT NULL,
                website_id TEXT NOT NULL,
                domain TEXT NOT NULL,
                intermediary_type TEXT NOT NULL,
                intermediary_name TEXT NOT NULL,
                intermediary_email TEXT DEFAULT '',
                verified_category TEXT NOT NULL,
                notice_status TEXT DEFAULT 'DRAFT',
                rule_version_hash TEXT NOT NULL,
                evidence_hashes_json TEXT DEFAULT '[]',
                notice_text TEXT NOT NULL,
                docx_path TEXT DEFAULT '',
                pdf_path TEXT DEFAULT '',
                created_by TEXT NOT NULL,
                approved_by TEXT,
                remarks TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS rules (
                id TEXT PRIMARY KEY,
                rule_group TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                weight INTEGER DEFAULT 10,
                keywords_json TEXT DEFAULT '[]',
                enabled INTEGER DEFAULT 1,
                is_builtin INTEGER DEFAULT 1,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS custom_categories (
                id TEXT PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                description TEXT DEFAULT '',
                template_clause TEXT DEFAULT '',
                is_builtin INTEGER DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS blacklist_sources (
                id TEXT PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                source_type TEXT DEFAULT 'Authorised Feed',
                reliability TEXT DEFAULT 'High',
                enabled INTEGER DEFAULT 1,
                domains_json TEXT DEFAULT '[]',
                last_updated TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_runs (
                id TEXT PRIMARY KEY,
                trigger_ref TEXT NOT NULL,
                status TEXT NOT NULL,
                steps_json TEXT DEFAULT '[]',
                started_at TEXT NOT NULL,
                finished_at TEXT
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor TEXT NOT NULL,
                role TEXT NOT NULL,
                action TEXT NOT NULL,
                target_id TEXT DEFAULT '',
                details TEXT DEFAULT '',
                timestamp_utc TEXT NOT NULL
            );
            """
        )


def rows_to_dicts(rows: List[sqlite3.Row]) -> List[Dict[str, Any]]:
    return [dict(r) for r in rows]


def safe_json_loads(raw: Optional[str], fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except Exception:
        return fallback


def get_setting(key: str, default: str = "") -> str:
    with get_db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str, now_iso: str) -> None:
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO settings (key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (key, value, now_iso),
        )
