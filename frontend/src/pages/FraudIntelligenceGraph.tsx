import React, { useEffect, useMemo, useState } from 'react';
import ReactFlow, {
  Background,
  Controls,
  Edge,
  MarkerType,
  MiniMap,
  Node,
  Position,
} from 'reactflow';
import 'reactflow/dist/style.css';
import { Filter, RefreshCw, Search } from 'lucide-react';
import { api } from '../api';
import { GraphEdge } from '../types';
import { Badge, relTypeMeta } from '../components/Badge';
import { ProvenanceDrawer } from '../components/ProvenanceDrawer';

const NODE_STYLE: Record<string, { border: string; bg: string; badge: string }> = {
  Domain: { border: '#38bdf8', bg: '#0b2540', badge: 'DOM' },
  Instagram: { border: '#a855f7', bg: '#26143d', badge: 'IG' },
  Telegram: { border: '#6366f1', bg: '#161b40', badge: 'TG' },
  Facebook: { border: '#60a5fa', bg: '#102445', badge: 'FB' },
  WhatsApp: { border: '#10b981', bg: '#092b22', badge: 'WA' },
  UPI: { border: '#f59e0b', bg: '#2e2007', badge: 'UPI' },
  IP: { border: '#f97316', bg: '#30170a', badge: 'IP' },
  Complaint: { border: '#94a3b8', bg: '#172235', badge: 'CMP' },
};

export function FraudIntelligenceGraph({ initialQuery = '' }: { initialQuery?: string }) {
  const [raw, setRaw] = useState<{ nodes: any[]; edges: GraphEdge[]; stats: any }>({
    nodes: [],
    edges: [],
    stats: { total_nodes: 0, total_edges: 0, connected_clusters: 0 },
  });
  const [cluster, setCluster] = useState('ALL');
  const [relType, setRelType] = useState('ALL');
  const [q, setQ] = useState(initialQuery);
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null);

  const load = async () => {
    const res = await api.graph({ cluster, rel_type: relType, q });
    setRaw(res);
  };

  useEffect(() => {
    load();
  }, [cluster, relType, q]);

  const { nodes, edges } = useMemo(() => {
    // Clean radial/grid layout by cluster so graph is instantly legible
    const groups: Record<string, any[]> = {};
    raw.nodes.forEach((n) => {
      const k = n.cluster_id || 'CL-01';
      groups[k] = groups[k] || [];
      groups[k].push(n);
    });
    const rfNodes: Node[] = [];
    const groupKeys = Object.keys(groups).sort();
    groupKeys.forEach((gk, gIdx) => {
      const list = groups[gk];
      const colOffset = (gIdx % 2) * 560;
      const rowOffset = Math.floor(gIdx / 2) * 430;
      const radius = Math.max(130, Math.min(200, list.length * 28));
      const cx = colOffset + 260;
      const cy = rowOffset + 195;
      list.forEach((n, idx) => {
        const angle = (2 * Math.PI * idx) / Math.max(1, list.length) - Math.PI / 2;
        const st = NODE_STYLE[n.type] || NODE_STYLE.Complaint;
        rfNodes.push({
          id: n.id,
          position: {
            x: cx + Math.cos(angle) * radius,
            y: cy + Math.sin(angle) * radius,
          },
          sourcePosition: Position.Right,
          targetPosition: Position.Left,
          data: {
            label: (
              <div className="px-2.5 py-1.5 text-left">
                <div className="flex items-center justify-between gap-2 mb-0.5">
                  <span
                    className="text-[9px] font-bold tracking-wider px-1.5 py-0.5 rounded"
                    style={{ backgroundColor: st.border + '25', color: st.border }}
                  >
                    {st.badge}
                  </span>
                  {n.risk_level && (
                    <span className="text-[9px] text-rose-300 font-semibold">{n.risk_level}</span>
                  )}
                </div>
                <div className="text-[11px] font-mono text-white max-w-[140px] truncate">{n.label}</div>
              </div>
            ),
          },
          style: {
            background: st.bg,
            border: `1.5px solid ${st.border}`,
            borderRadius: 10,
            padding: 0,
            boxShadow: '0 6px 18px rgba(0,0,0,0.45)',
          },
        });
      });
    });

    const rfEdges: Edge[] = raw.edges.map((e) => {
      const m = relTypeMeta(e.relationship_type);
      return {
        id: e.id,
        source: e.source,
        target: e.target,
        label: m.label,
        labelStyle: { fill: '#e2e8f0', fontSize: 10, fontWeight: 500 },
        labelBgStyle: { fill: '#0b1626', fillOpacity: 0.9 },
        labelBgPadding: [4, 2],
        labelBgBorderRadius: 4,
        style: {
          stroke: m.color,
          strokeWidth: e.verification_status === 'Confirmed' ? 2.2 : 1.6,
          strokeDasharray: m.dash,
        },
        markerEnd: { type: MarkerType.ArrowClosed, color: m.color, width: 14, height: 14 },
        data: e,
      };
    });

    return { nodes: rfNodes, edges: rfEdges };
  }, [raw]);

  return (
    <div className="space-y-4">
      {/* Controls */}
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Filter node or indicator..."
              className="rounded-lg bg-navy-900 border border-navy-600 pl-8 pr-3 py-1.5 text-xs text-white focus:outline-none focus:border-sky-500 w-52"
            />
          </div>
          <div className="flex items-center gap-1.5">
            <Filter className="w-3.5 h-3.5 text-slate-400" />
            <select
              value={cluster}
              onChange={(e) => setCluster(e.target.value)}
              className="rounded-lg bg-navy-900 border border-navy-600 px-2.5 py-1.5 text-xs text-white"
            >
              <option value="ALL">All Clusters</option>
              <option value="CL-01">CL-01 (Investment)</option>
              <option value="CL-02">CL-02 (Banking/KYC)</option>
              <option value="CL-03">CL-03 (Task Scam)</option>
              <option value="CL-04">CL-04 (Loan APK)</option>
            </select>
            <select
              value={relType}
              onChange={(e) => setRelType(e.target.value)}
              className="rounded-lg bg-navy-900 border border-navy-600 px-2.5 py-1.5 text-xs text-white"
            >
              <option value="ALL">All 5 Relationship Types</option>
              <option value="SAME_PUBLIC_IDENTIFIER">Same Public Identifier</option>
              <option value="SHARED_INFRASTRUCTURE">Shared Infrastructure</option>
              <option value="PUBLICLY_DOCUMENTED_INTERACTION">Publicly Documented</option>
              <option value="SIMILARITY_BASED_ASSOCIATION">Similarity-Based</option>
              <option value="UNVERIFIED_RELATIONSHIP">Unverified Lead</option>
            </select>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Badge tone="sky">{raw.stats.total_nodes} Nodes</Badge>
          <Badge tone="indigo">{raw.stats.total_edges} Edges</Badge>
          <Badge tone="emerald">{raw.stats.connected_clusters} Clusters</Badge>
          <button
            onClick={load}
            className="p-1.5 rounded-lg bg-navy-800 hover:bg-navy-700 border border-navy-600 text-slate-300"
            title="Refresh graph"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Interactive Canvas */}
      <div className="glass-panel rounded-2xl overflow-hidden relative h-[560px]">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onEdgeClick={(_, edge) => setSelectedEdge(edge.data as GraphEdge)}
          fitView
          fitViewOptions={{ padding: 0.16 }}
        >
          <Background color="#1e3554" gap={26} size={1} />
          <Controls />
          <MiniMap nodeColor="#38bdf8" maskColor="rgba(6, 13, 24, 0.75)" />
        </ReactFlow>

        {/* Legend */}
        <div className="absolute bottom-3 left-14 bg-navy-900/90 border border-navy-600 rounded-xl px-3 py-2 flex flex-wrap items-center gap-3 text-[11px] backdrop-blur">
          <span className="text-slate-400 font-semibold">Click any edge for Provenance Card:</span>
          {[
            'SAME_PUBLIC_IDENTIFIER',
            'SHARED_INFRASTRUCTURE',
            'PUBLICLY_DOCUMENTED_INTERACTION',
            'SIMILARITY_BASED_ASSOCIATION',
            'UNVERIFIED_RELATIONSHIP',
          ].map((rt) => {
            const m = relTypeMeta(rt);
            return (
              <span key={rt} className="flex items-center gap-1.5 text-slate-200">
                <span className="w-4 h-0.5 inline-block" style={{ backgroundColor: m.color }} />
                {m.label}
              </span>
            );
          })}
        </div>
      </div>

      <ProvenanceDrawer
        edge={selectedEdge}
        onClose={() => setSelectedEdge(null)}
        onUpdated={() => {
          load();
        }}
      />
    </div>
  );
}
