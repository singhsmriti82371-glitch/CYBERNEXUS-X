from __future__ import annotations

import uuid
from collections import deque
from typing import Any, Dict, List, Optional, Set

try:
    import networkx as nx  # type: ignore
except Exception:
    nx = None

from ..auth import utc_now_iso
from ..database import get_db, rows_to_dicts, safe_json_loads


def build_graph_payload(
    *,
    cluster_id: Optional[str] = None,
    rel_type: Optional[str] = None,
    min_confidence: int = 0,
    search: Optional[str] = None,
) -> Dict[str, Any]:
    with get_db() as conn:
        rels = rows_to_dicts(conn.execute("SELECT * FROM relationships").fetchall())
        websites = {w["domain"]: w for w in rows_to_dicts(conn.execute("SELECT * FROM websites").fetchall())}
        complaints = {c["id"]: c for c in rows_to_dicts(conn.execute("SELECT * FROM complaints").fetchall())}

    nodes_map: Dict[str, Dict[str, Any]] = {}
    edges: List[Dict[str, Any]] = []
    adj: Dict[str, Set[str]] = {}

    for r in rels:
        if rel_type and rel_type != "ALL" and r["relationship_type"] != rel_type:
            continue
        if int(r["confidence"]) < min_confidence:
            continue
        ev_refs = safe_json_loads(r.get("evidence_refs_json"), [])
        s_id, t_id = r["source_node_id"], r["target_node_id"]

        # Optional cluster/search filter
        if cluster_id and cluster_id != "ALL":
            s_cluster = websites.get(r["source_label"], {}).get("cluster_id") or complaints.get(r["source_label"], {}).get("cluster_id")
            t_cluster = websites.get(r["target_label"], {}).get("cluster_id") or complaints.get(r["target_label"], {}).get("cluster_id")
            # Keep edge if either endpoint matches cluster
            with get_db() as conn:
                ind_row = conn.execute(
                    "SELECT cluster_id FROM indicators WHERE canonical_value IN (?, ?) AND cluster_id IS NOT NULL LIMIT 1",
                    (r["source_label"].lower().lstrip("@"), r["target_label"].lower().lstrip("@")),
                ).fetchone()
            ind_cluster = ind_row["cluster_id"] if ind_row else None
            if cluster_id not in (s_cluster, t_cluster, ind_cluster):
                continue

        if search:
            q = search.lower()
            if q not in r["source_label"].lower() and q not in r["target_label"].lower() and q not in r["why_related"].lower():
                continue

        for nid, label, ntype in [(s_id, r["source_label"], r["source_type"]), (t_id, r["target_label"], r["target_type"])]:
            if nid not in nodes_map:
                risk_level = None
                bl_status = None
                node_cluster = None
                if ntype == "Domain" and label in websites:
                    w = websites[label]
                    risk_level = safe_json_loads(w.get("website_risk_json"), {}).get("risk_level")
                    bl_status = w.get("blacklist_status")
                    node_cluster = w.get("cluster_id")
                elif ntype == "Complaint" and label in complaints:
                    node_cluster = complaints[label].get("cluster_id")
                nodes_map[nid] = {
                    "id": nid,
                    "label": label,
                    "type": ntype,
                    "risk_level": risk_level,
                    "blacklist_status": bl_status,
                    "cluster_id": node_cluster,
                }

        edges.append({
            "id": r["id"],
            "source": s_id,
            "target": t_id,
            "source_label": r["source_label"],
            "target_label": r["target_label"],
            "relationship_type": r["relationship_type"],
            "access_basis": r["access_basis"],
            "confidence": r["confidence"],
            "why_related": r["why_related"],
            "evidence_refs": ev_refs,
            "limitations": r["limitations"],
            "verification_status": r["verification_status"],
            "attribution_asserted": bool(r["attribution_asserted"]),
            "officer_remarks": r["officer_remarks"] or "",
            "verified_by": r["verified_by"],
            "verified_at": r["verified_at"],
        })
        adj.setdefault(s_id, set()).add(t_id)
        adj.setdefault(t_id, set()).add(s_id)

    # Calculate connected components (candidate fraud clusters) via BFS
    visited: Set[str] = set()
    components: List[Set[str]] = []
    for node in adj:
        if node in visited:
            continue
        comp: Set[str] = set()
        queue = deque([node])
        while queue:
            cur = queue.popleft()
            if cur in visited:
                continue
            visited.add(cur)
            comp.add(cur)
            for nb in adj.get(cur, ()):
                if nb not in visited:
                    queue.append(nb)
        components.append(comp)
    for idx, comp in enumerate(sorted(components, key=len, reverse=True), 1):
        for nid in comp:
            if nid in nodes_map and not nodes_map[nid].get("cluster_id"):
                nodes_map[nid]["cluster_id"] = f"CL-{idx:02d}"

    return {
        "nodes": list(nodes_map.values()),
        "edges": edges,
        "stats": {
            "total_nodes": len(nodes_map),
            "total_edges": len(edges),
            "connected_clusters": len(components),
        },
    }


def find_shortest_path(source_id: str, target_id: str) -> Dict[str, Any]:
    with get_db() as conn:
        rels = rows_to_dicts(conn.execute("SELECT source_node_id, target_node_id, id, relationship_type FROM relationships").fetchall())
    adj: Dict[str, Set[str]] = {}
    edge_lookup: Dict[tuple, Dict[str, Any]] = {}
    for r in rels:
        adj.setdefault(r["source_node_id"], set()).add(r["target_node_id"])
        adj.setdefault(r["target_node_id"], set()).add(r["source_node_id"])
        edge_lookup[(r["source_node_id"], r["target_node_id"])] = r
        edge_lookup[(r["target_node_id"], r["source_node_id"])] = r
    if source_id not in adj or target_id not in adj:
        return {"found": False, "path_nodes": [], "path_edges": []}
    if source_id == target_id:
        return {"found": True, "path_nodes": [source_id], "path_edges": [], "hops": 0}
    queue = deque([[source_id]])
    seen: Set[str] = {source_id}
    while queue:
        path = queue.popleft()
        cur = path[-1]
        for nb in adj.get(cur, ()):
            if nb in seen:
                continue
            new_path = path + [nb]
            if nb == target_id:
                p_edges = [edge_lookup[(new_path[i], new_path[i + 1])]["id"] for i in range(len(new_path) - 1)]
                return {"found": True, "path_nodes": new_path, "path_edges": p_edges, "hops": len(new_path) - 1}
            seen.add(nb)
            queue.append(new_path)
    return {"found": False, "path_nodes": [], "path_edges": []}


def add_relationship_if_new(
    *,
    source_node_id: str,
    target_node_id: str,
    source_label: str,
    target_label: str,
    source_type: str,
    target_type: str,
    relationship_type: str,
    access_basis: str,
    confidence: int,
    why_related: str,
    evidence_refs: List[Dict[str, Any]],
    limitations: str,
    verification_status: str = "Pending",
) -> str:
    import json

    with get_db() as conn:
        existing = conn.execute(
            """
            SELECT id FROM relationships
            WHERE ((source_node_id = ? AND target_node_id = ?) OR (source_node_id = ? AND target_node_id = ?))
              AND relationship_type = ?
            """,
            (source_node_id, target_node_id, target_node_id, source_node_id, relationship_type),
        ).fetchone()
        if existing:
            return existing["id"]
        rid = f"REL-{uuid.uuid4().hex[:8].upper()}"
        conn.execute(
            """
            INSERT INTO relationships (
                id, source_node_id, target_node_id, source_label, target_label,
                source_type, target_type, relationship_type, access_basis, confidence,
                why_related, evidence_refs_json, limitations, verification_status,
                attribution_asserted, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                rid, source_node_id, target_node_id, source_label, target_label,
                source_type, target_type, relationship_type, access_basis, confidence,
                why_related, json.dumps(evidence_refs), limitations, verification_status, utc_now_iso(),
            ),
        )
        return rid
