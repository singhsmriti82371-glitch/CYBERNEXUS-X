from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

from fastapi import Header, HTTPException

from .database import get_db
from .schemas import ROLES


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass
class Actor:
    name: str
    role: str


ROLE_PERMISSIONS = {
    "Analyst": {"view", "ingest", "run_agents", "propose_verify", "create_notice", "monitor", "export"},
    "Senior Investigator": {"view", "ingest", "run_agents", "verify", "propose_verify", "create_notice", "recommend_notice", "monitor", "export", "attribute"},
    "Approving Officer": {"view", "verify", "edit_rules", "approve_notice", "recommend_notice", "create_notice", "export", "audit_full", "attribute"},
    "Auditor": {"view", "export", "audit_full"},
}


def get_actor(
    x_actor_name: str = Header(default="Officer A. Verma"),
    x_actor_role: str = Header(default="Senior Investigator"),
) -> Actor:
    role = x_actor_role if x_actor_role in ROLES else "Senior Investigator"
    name = (x_actor_name or "Officer").strip()[:80]
    return Actor(name=name, role=role)


def require_perm(actor: Actor, permission: str) -> None:
    allowed = ROLE_PERMISSIONS.get(actor.role, set())
    if permission not in allowed:
        raise HTTPException(
            status_code=403,
            detail=f"Role '{actor.role}' lacks permission '{permission}'. Switch role in top bar to perform this action.",
        )


def log_audit(actor_name: str, role: str, action: str, target_id: str = "", details: str = "") -> None:
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO audit_logs (actor, role, action, target_id, details, timestamp_utc)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (actor_name, role, action, target_id, details[:2000], utc_now_iso()),
        )
