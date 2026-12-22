import React, { useState } from 'react';
import { AlertTriangle, CheckCircle2, FileCheck2, ShieldAlert, X } from 'lucide-react';
import { GraphEdge } from '../types';
import { api } from '../api';
import { Badge, accessBasisTone, relTypeMeta, statusTone } from './Badge';

export function ProvenanceDrawer({
  edge,
  onClose,
  onUpdated,
}: {
  edge: GraphEdge | null;
  onClose: () => void;
  onUpdated: () => void;
}) {
  const [remarks, setRemarks] = useState(edge?.officer_remarks || '');
  const [evId, setEvId] = useState('');
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState('');

  if (!edge) return null;
  const meta = relTypeMeta(edge.relationship_type);

  const handleVerify = async (status: string, attribution = false) => {
    setSaving(true);
    setMsg('');
    try {
      await api.verifyRelationship(edge.id, {
        verification_status: status,
        officer_remarks: remarks,
        attribution_asserted: attribution,
        supporting_evidence_id: attribution ? evId.trim() : undefined,
      });
      setMsg(attribution ? 'Formal attribution recorded with audit trail.' : `Updated status to ${status}.`);
      onUpdated();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-y-0 right-0 w-full max-w-md z-50 bg-navy-850/95 border-l border-navy-600 shadow-2xl backdrop-blur-md flex flex-col">
      <div className="px-5 py-4 border-b border-navy-700 flex items-center justify-between">
        <div>
          <div className="text-[11px] uppercase tracking-widest text-sky-400 font-semibold">
            3-Question Provenance Engine
          </div>
          <h3 className="text-base font-semibold text-white mt-0.5">Relationship Evidence Card</h3>
        </div>
        <button
          onClick={onClose}
          className="p-1.5 rounded-lg hover:bg-navy-700 text-slate-400 hover:text-white transition"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-5">
        <div className="rounded-xl bg-navy-800 border border-navy-600 p-3.5 space-y-2">
          <div className="flex items-center gap-2 flex-wrap">
            <Badge tone={meta.tone}>{meta.label}</Badge>
            <Badge tone={accessBasisTone(edge.access_basis)}>{edge.access_basis}</Badge>
            <Badge tone={statusTone(edge.verification_status)}>{edge.verification_status}</Badge>
          </div>
          <div className="text-sm font-mono text-slate-200 pt-1 break-all">
            {edge.source_label} <span className="text-sky-400 mx-1">↔</span> {edge.target_label}
          </div>
          <div className="flex items-center justify-between text-xs text-slate-400 pt-1">
            <span>Confidence Score (Advisory)</span>
            <span className="font-mono font-semibold text-sky-300">{edge.confidence}/100</span>
          </div>
          <div className="w-full h-1.5 rounded-full bg-navy-950 overflow-hidden">
            <div
              className="h-full rounded-full"
              style={{ width: `${edge.confidence}%`, backgroundColor: meta.color }}
            />
          </div>
        </div>

        {/* Question 1 */}
        <section className="space-y-1.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-sky-300 flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5" /> 1. Why does the system believe they are related?
          </h4>
          <p className="text-sm text-slate-200 bg-navy-800/80 border border-navy-700 rounded-lg p-3 leading-relaxed">
            {edge.why_related}
          </p>
        </section>

        {/* Question 2 */}
        <section className="space-y-1.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-emerald-300 flex items-center gap-1.5">
            <FileCheck2 className="w-3.5 h-3.5" /> 2. What actual evidence supports this?
          </h4>
          <div className="space-y-1.5">
            {edge.evidence_refs.length ? (
              edge.evidence_refs.map((ev, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between bg-navy-800/80 border border-navy-700 rounded-lg px-3 py-2 text-xs"
                >
                  <span className="font-mono text-emerald-300">{ev.id}</span>
                  <span className="text-slate-400">{ev.type}</span>
                </div>
              ))
            ) : (
              <div className="text-xs text-slate-400 italic">No artifact attached yet.</div>
            )}
          </div>
        </section>

        {/* Question 3 */}
        <section className="space-y-1.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-amber-300 flex items-center gap-1.5">
            <AlertTriangle className="w-3.5 h-3.5" /> 3. What information is missing / limitations?
          </h4>
          <p className="text-xs text-amber-100/90 bg-amber-500/10 border border-amber-500/25 rounded-lg p-3 leading-relaxed">
            {edge.limitations}
          </p>
        </section>

        {/* Compliance Banner */}
        <div className="flex items-start gap-2 rounded-lg bg-indigo-500/10 border border-indigo-500/25 p-3 text-xs text-indigo-200">
          <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-indigo-300" />
          <span>
            <strong>Association ≠ Proven Ownership.</strong> AI never declares common identity. Formal
            attribution requires a Senior/Approving Officer citing authorised disclosure evidence.
          </span>
        </div>

        {/* Officer Verification */}
        <section className="space-y-2.5 pt-2 border-t border-navy-700">
          <label className="text-xs font-semibold text-slate-300 block">Investigator Remarks</label>
          <textarea
            value={remarks}
            onChange={(e) => setRemarks(e.target.value)}
            rows={2}
            placeholder="Record verification rationale..."
            className="w-full rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-sky-500"
          />
          <div className="grid grid-cols-3 gap-2">
            <button
              disabled={saving}
              onClick={() => handleVerify('Confirmed')}
              className="px-2.5 py-2 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/30 border border-emerald-500/40 text-emerald-200 text-xs font-medium transition"
            >
              Confirm
            </button>
            <button
              disabled={saving}
              onClick={() => handleVerify('Uncertain')}
              className="px-2.5 py-2 rounded-lg bg-amber-600/20 hover:bg-amber-600/30 border border-amber-500/40 text-amber-200 text-xs font-medium transition"
            >
              Uncertain
            </button>
            <button
              disabled={saving}
              onClick={() => handleVerify('Rejected')}
              className="px-2.5 py-2 rounded-lg bg-rose-600/20 hover:bg-rose-600/30 border border-rose-500/40 text-rose-200 text-xs font-medium transition"
            >
              Reject
            </button>
          </div>

          <div className="pt-2 space-y-2">
            <label className="text-[11px] text-slate-400 block">
              Optional Formal Attribution (requires authorised disclosure ID, e.g. EV-DSC-001)
            </label>
            <div className="flex gap-2">
              <input
                value={evId}
                onChange={(e) => setEvId(e.target.value)}
                placeholder="EV-DSC-001"
                className="flex-1 rounded-lg bg-navy-900 border border-navy-600 px-2.5 py-1.5 text-xs font-mono text-slate-100 focus:outline-none focus:border-indigo-400"
              />
              <button
                disabled={saving || !evId.trim()}
                onClick={() => handleVerify('Confirmed', true)}
                className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-white text-xs font-medium transition"
              >
                Assert Link
              </button>
            </div>
          </div>

          {msg && <div className="text-xs text-sky-300 font-medium pt-1">{msg}</div>}
        </section>
      </div>
    </div>
  );
}
