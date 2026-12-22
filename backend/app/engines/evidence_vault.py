from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..auth import utc_now_iso
from ..config import EVIDENCE_DIR
from ..database import get_db, rows_to_dicts, safe_json_loads


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def store_evidence(
    *,
    artifact_type: str,
    title: str,
    content_bytes: bytes,
    filename_ext: str,
    mime_type: str,
    source_method: str,
    access_basis: str = "PUBLIC_WEB",
    case_ref: str = "",
    related_website_id: Optional[str] = None,
    related_indicator: str = "",
    perceptual_hash: str = "",
    metadata: Optional[Dict[str, Any]] = None,
    captured_by: str = "Evidence Agent",
    actor_role: str = "System Agent",
    custom_id: Optional[str] = None,
) -> Dict[str, Any]:
    artifact_id = custom_id or f"EV-{uuid.uuid4().hex[:8].upper()}"
    safe_ext = filename_ext if filename_ext.startswith(".") else f".{filename_ext}"
    file_path = EVIDENCE_DIR / f"{artifact_id}{safe_ext}"
    file_path.write_bytes(content_bytes)

    digest = sha256_bytes(content_bytes)
    now = utc_now_iso()
    meta_json = json.dumps(metadata or {})

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO evidence_artifacts (
                id, artifact_type, title, case_ref, related_website_id, related_indicator,
                access_basis, source_method, file_path, mime_type, file_size, sha256_hash,
                perceptual_hash, metadata_json, captured_by, captured_at, is_tampered_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                artifact_id, artifact_type, title, case_ref, related_website_id, related_indicator,
                access_basis, source_method, str(file_path), mime_type, len(content_bytes), digest,
                perceptual_hash, meta_json, captured_by, now,
            ),
        )
        conn.execute(
            """
            INSERT INTO chain_of_custody (
                artifact_id, event_type, actor, role, recorded_hash, computed_hash,
                integrity_status, details, timestamp_utc
            ) VALUES (?, 'CAPTURED', ?, ?, ?, ?, 'MATCH', ?, ?)
            """,
            (artifact_id, captured_by, actor_role, digest, digest, f"Initial capture via {source_method}", now),
        )

    return {
        "id": artifact_id,
        "title": title,
        "sha256_hash": digest,
        "perceptual_hash": perceptual_hash,
        "file_path": str(file_path),
        "captured_at": now,
    }


def verify_evidence(artifact_id: str, actor_name: str, actor_role: str) -> Dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM evidence_artifacts WHERE id = ?", (artifact_id,)).fetchone()
        if not row:
            raise FileNotFoundError(f"Evidence {artifact_id} not found")
        path = Path(row["file_path"])
        recorded = row["sha256_hash"]
        if not path.exists():
            computed = "MISSING_FILE"
            status = "MISSING"
        else:
            computed = sha256_file(path)
            status = "MATCH" if computed == recorded else "TAMPERED"
        now = utc_now_iso()
        conn.execute(
            """
            INSERT INTO chain_of_custody (
                artifact_id, event_type, actor, role, recorded_hash, computed_hash,
                integrity_status, details, timestamp_utc
            ) VALUES (?, 'INTEGRITY_VERIFIED', ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                artifact_id, actor_name, actor_role, recorded, computed, status,
                "SHA-256 verification passed" if status == "MATCH" else "CRITICAL: File digest mismatch detected!",
                now,
            ),
        )
        return {
            "artifact_id": artifact_id,
            "integrity_status": status,
            "recorded_hash": recorded,
            "computed_hash": computed,
            "verified_at": now,
        }


def toggle_tamper_demo(artifact_id: str, actor_name: str, actor_role: str) -> Dict[str, Any]:
    """Safe hackathon demo helper: flips 1 byte of a synthetic copy to demonstrate live SHA-256 tamper detection, or restores it."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM evidence_artifacts WHERE id = ?", (artifact_id,)).fetchone()
        if not row:
            raise FileNotFoundError(f"Evidence {artifact_id} not found")
        path = Path(row["file_path"])
        backup_path = path.with_suffix(path.suffix + ".orig")
        now = utc_now_iso()
        if row["is_tampered_demo"] == 0:
            orig_bytes = path.read_bytes()
            backup_path.write_bytes(orig_bytes)
            tampered = orig_bytes + b"\x00"
            path.write_bytes(tampered)
            conn.execute("UPDATE evidence_artifacts SET is_tampered_demo = 1 WHERE id = ?", (artifact_id,))
            conn.execute(
                """
                INSERT INTO chain_of_custody (
                    artifact_id, event_type, actor, role, recorded_hash, computed_hash,
                    integrity_status, details, timestamp_utc
                ) VALUES (?, 'TAMPER_SIMULATION_ON', ?, ?, ?, ?, 'TAMPERED', ?, ?)
                """,
                (artifact_id, actor_name, actor_role, row["sha256_hash"], sha256_bytes(tampered),
                 "Demo: Appended 1 byte to demonstrate SHA-256 mismatch detection.", now),
            )
            return {"artifact_id": artifact_id, "tampered_demo": True, "message": "Demo tamper applied (1 byte appended). Run Verify Integrity to detect."}
        else:
            if backup_path.exists():
                restored = backup_path.read_bytes()
                path.write_bytes(restored)
                backup_path.unlink(missing_ok=True)
            conn.execute("UPDATE evidence_artifacts SET is_tampered_demo = 0 WHERE id = ?", (artifact_id,))
            conn.execute(
                """
                INSERT INTO chain_of_custody (
                    artifact_id, event_type, actor, role, recorded_hash, computed_hash,
                    integrity_status, details, timestamp_utc
                ) VALUES (?, 'TAMPER_SIMULATION_RESTORED', ?, ?, ?, ?, 'MATCH', ?, ?)
                """,
                (artifact_id, actor_name, actor_role, row["sha256_hash"], sha256_file(path),
                 "Demo: Restored original verified artifact bytes.", now),
            )
            return {"artifact_id": artifact_id, "tampered_demo": False, "message": "Original bytes restored. Verify Integrity will now return MATCH."}


def list_evidence() -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = rows_to_dicts(conn.execute("SELECT * FROM evidence_artifacts ORDER BY captured_at DESC").fetchall())
        for r in rows:
            r["metadata"] = safe_json_loads(r.pop("metadata_json", "{}"), {})
            latest = conn.execute(
                "SELECT integrity_status, timestamp_utc FROM chain_of_custody WHERE artifact_id = ? ORDER BY id DESC LIMIT 1",
                (r["id"],),
            ).fetchone()
            r["last_integrity_status"] = latest["integrity_status"] if latest else "UNKNOWN"
            r["last_verified_at"] = latest["timestamp_utc"] if latest else r["captured_at"]
            r["download_url"] = f"/api/evidence/{r['id']}/file"
        return rows


def get_chain_of_custody(artifact_id: str) -> List[Dict[str, Any]]:
    with get_db() as conn:
        return rows_to_dicts(
            conn.execute("SELECT * FROM chain_of_custody WHERE artifact_id = ? ORDER BY id DESC", (artifact_id,)).fetchall()
        )
