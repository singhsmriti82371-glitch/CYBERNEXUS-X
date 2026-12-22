import React, { useEffect, useState } from 'react';
import {
  Bot,
  FileSpreadsheet,
  Play,
  PlusCircle,
  Search,
  UploadCloud,
} from 'lucide-react';
import { api } from '../api';
import { Complaint } from '../types';
import { Badge, accessBasisTone } from '../components/Badge';

const IND_TONE: Record<string, any> = {
  Domain: 'sky',
  URL: 'sky',
  Instagram: 'violet',
  Telegram: 'indigo',
  Facebook: 'indigo',
  WhatsApp: 'emerald',
  UPI: 'amber',
  PaymentLink: 'orange',
  CryptoWallet: 'rose',
  Email: 'slate',
  Phone: 'emerald',
  BankIFSC: 'amber',
};

export function ComplaintExplorer() {
  const [complaints, setComplaints] = useState<Complaint[]>([]);
  const [selected, setSelected] = useState<Complaint | null>(null);
  const [q, setQ] = useState('');
  const [uploading, setUploading] = useState(false);
  const [agentMsg, setAgentMsg] = useState('');
  const [showDisclosure, setShowDisclosure] = useState(false);
  const [discForm, setDiscForm] = useState({
    access_basis: 'AUTHORISED_DISCLOSURE',
    source_label: 'Demo PSP Nodal Return',
    related_complaint_id: 'NCRP-2026-1001',
    raw_content: 'UPI mulepool77@axl linked to settlement transfers.',
    notes: 'Synthetic authorised disclosure sample.',
  });

  const load = async () => {
    const res = await api.complaints(q);
    setComplaints(res);
    if (!selected && res.length > 0) setSelected(res[0]);
  };

  useEffect(() => {
    load();
  }, [q]);

  const handleUpload = async (file: File) => {
    setUploading(true);
    setAgentMsg('Running 6-Agent LangGraph pipeline on uploaded NCRP file...');
    try {
      const res = await api.uploadComplaints(file);
      setAgentMsg(`Ingested ${res.ingested} complaint(s) (skipped ${res.skipped}). Extracted indicators, captured passive evidence & updated graph.`);
      await load();
    } catch (e: any) {
      setAgentMsg(`Upload error: ${e.message}`);
    } finally {
      setUploading(false);
    }
  };

  const handleRunAgent = async (cid: string) => {
    setAgentMsg(`Re-running 6 controlled agents for ${cid}...`);
    try {
      const res = await api.runAgents(cid);
      setAgentMsg(`${res.run_id}: ${res.indicators_found} indicators, ${res.websites_processed} sites, ${res.evidence_created} evidence items.`);
      await load();
    } catch (e: any) {
      setAgentMsg(`Agent error: ${e.message}`);
    }
  };

  const handleDisclosureSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.importDisclosure(discForm);
      setAgentMsg(`Imported ${discForm.access_basis} (${res.evidence.id}) — SHA-256 verified, ${res.links_created} graph links created.`);
      setShowDisclosure(false);
      await load();
    } catch (err: any) {
      setAgentMsg(`Disclosure error: ${err.message}`);
    }
  };

  return (
    <div className="space-y-5">
      {/* Upload + Lawful Disclosure Bar */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <label className="lg:col-span-2 glass-panel rounded-2xl p-5 border-dashed border-2 border-navy-500 hover:border-sky-500/60 transition cursor-pointer flex items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="w-11 h-11 rounded-xl bg-sky-500/15 border border-sky-500/30 flex items-center justify-center">
              <UploadCloud className="w-5 h-5 text-sky-400" />
            </div>
            <div>
              <div className="text-sm font-semibold text-white">
                {uploading ? 'Processing NCRP Batch...' : 'Upload Daily NCRP XLSX / CSV'}
              </div>
              <div className="text-xs text-slate-400 mt-0.5">
                Auto-parses <span className="text-sky-300 font-mono">Crime Additional Information</span> &amp;{' '}
                <span className="text-sky-300 font-mono">Suspect Details</span> (English + Hinglish)
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <a
              href="/api/samples/ncrp_sample_batch.csv"
              onClick={(e) => e.stopPropagation()}
              className="px-3 py-1.5 rounded-lg bg-navy-700 hover:bg-navy-600 text-xs text-slate-200 flex items-center gap-1.5"
            >
              <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-400" /> Sample CSV
            </a>
            <input
              type="file"
              accept=".csv,.xlsx,.xls"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleUpload(f);
                e.target.value = '';
              }}
            />
          </div>
        </label>

        <button
          onClick={() => setShowDisclosure(!showDisclosure)}
          className="glass-panel rounded-2xl p-5 text-left hover:border-indigo-500/50 transition flex items-center gap-3.5"
        >
          <div className="w-11 h-11 rounded-xl bg-indigo-500/15 border border-indigo-500/30 flex items-center justify-center shrink-0">
            <PlusCircle className="w-5 h-5 text-indigo-400" />
          </div>
          <div>
            <div className="text-sm font-semibold text-white">Import Lawful Disclosure</div>
            <div className="text-xs text-slate-400 mt-0.5">
              Victim-submitted exports or authorised platform/PSP returns
            </div>
          </div>
        </button>
      </div>

      {agentMsg && (
        <div className="rounded-xl bg-sky-500/10 border border-sky-500/30 px-4 py-2.5 text-xs text-sky-200 flex items-center gap-2">
          <Bot className="w-4 h-4 text-sky-400 shrink-0" />
          <span>{agentMsg}</span>
        </div>
      )}

      {showDisclosure && (
        <form onSubmit={handleDisclosureSubmit} className="glass-panel rounded-2xl p-5 grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="md:col-span-2 text-sm font-semibold text-indigo-300">
            Authorised Disclosure / Victim-Submitted Evidence Importer (Compliance-Tagged)
          </div>
          <select
            value={discForm.access_basis}
            onChange={(e) => setDiscForm({ ...discForm, access_basis: e.target.value })}
            className="rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white"
          >
            <option value="AUTHORISED_DISCLOSURE">AUTHORISED_DISCLOSURE (Platform / Bank / PSP Return)</option>
            <option value="VICTIM_SUBMITTED">VICTIM_SUBMITTED (Voluntary Chat / Screenshot)</option>
          </select>
          <input
            value={discForm.source_label}
            onChange={(e) => setDiscForm({ ...discForm, source_label: e.target.value })}
            placeholder="Source Label"
            className="rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white"
          />
          <input
            value={discForm.related_complaint_id}
            onChange={(e) => setDiscForm({ ...discForm, related_complaint_id: e.target.value })}
            placeholder="Linked Complaint ID (e.g. NCRP-2026-1001)"
            className="rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white font-mono"
          />
          <input
            value={discForm.raw_content}
            onChange={(e) => setDiscForm({ ...discForm, raw_content: e.target.value })}
            placeholder="Disclosed text / identifiers (auto-extracted & SHA-256 hashed)"
            className="rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white"
          />
          <div className="md:col-span-2 flex justify-end gap-2">
            <button type="button" onClick={() => setShowDisclosure(false)} className="px-3 py-1.5 text-xs text-slate-300 rounded-lg bg-navy-700">
              Cancel
            </button>
            <button type="submit" className="px-4 py-1.5 text-xs font-medium text-white rounded-lg bg-indigo-600 hover:bg-indigo-500">
              Hash &amp; Import Record
            </button>
          </div>
        </form>
      )}

      {/* Search + Split View */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 glass-panel rounded-2xl overflow-hidden flex flex-col">
          <div className="p-4 border-b border-navy-700 flex items-center justify-between gap-3">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search complaint ID, narrative, handle, UPI, domain..."
                className="w-full rounded-lg bg-navy-900 border border-navy-600 pl-9 pr-3 py-2 text-xs text-white focus:outline-none focus:border-sky-500"
              />
            </div>
            <Badge tone="sky">{complaints.length} Records</Badge>
          </div>
          <div className="overflow-x-auto max-h-[540px] overflow-y-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-navy-800/90 text-slate-400 uppercase tracking-wider text-[10px] sticky top-0">
                <tr>
                  <th className="px-4 py-3">Complaint ID</th>
                  <th className="px-4 py-3">AI Fraud Type</th>
                  <th className="px-4 py-3">Loss</th>
                  <th className="px-4 py-3">Indicators</th>
                  <th className="px-4 py-3">Cluster</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-navy-700/70">
                {complaints.map((c) => {
                  const active = selected?.id === c.id;
                  return (
                    <tr
                      key={c.id}
                      onClick={() => setSelected(c)}
                      className={`cursor-pointer transition ${active ? 'bg-sky-500/12' : 'hover:bg-navy-800/60'}`}
                    >
                      <td className="px-4 py-3">
                        <div className="font-mono font-semibold text-white">{c.id}</div>
                        <div className="text-[11px] text-slate-400">{c.complaint_date}</div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="text-slate-200">{c.ai_fraud_type}</div>
                        <div className="text-[11px] text-slate-400">{c.state_district}</div>
                      </td>
                      <td className="px-4 py-3 font-mono text-amber-300">
                        {c.claimed_loss > 0 ? `₹${c.claimed_loss.toLocaleString('en-IN')}` : '₹0'}
                      </td>
                      <td className="px-4 py-3">
                        <Badge tone="sky">{c.indicators.length} IOCs</Badge>
                      </td>
                      <td className="px-4 py-3">
                        <Badge tone="indigo">{c.cluster_id || '—'}</Badge>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Detail Pane */}
        <div className="xl:col-span-5 glass-panel rounded-2xl p-5 space-y-4">
          {!selected ? (
            <div className="text-sm text-slate-400 py-12 text-center">Select a complaint to inspect extracted indicators.</div>
          ) : (
            <>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-base font-bold text-white">{selected.id}</span>
                    <Badge tone={accessBasisTone(selected.access_basis)}>{selected.access_basis}</Badge>
                  </div>
                  <div className="text-xs text-slate-400 mt-1">
                    {selected.state_district} • {selected.complaint_date} • Source: {selected.source_file}
                  </div>
                </div>
                <button
                  onClick={() => handleRunAgent(selected.id)}
                  className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-medium flex items-center gap-1.5 shrink-0"
                >
                  <Play className="w-3 h-3" /> Run Agents
                </button>
              </div>

              <div className="rounded-xl bg-navy-800/80 border border-navy-700 p-3.5 space-y-1.5">
                <div className="text-[11px] uppercase tracking-wider text-sky-400 font-semibold">AI Narrative Summary (Advisory)</div>
                <p className="text-xs text-slate-200 leading-relaxed">{selected.ai_summary}</p>
                <div className="text-[11px] text-slate-400 pt-1">
                  Suggested Category: <span className="text-white font-medium">{selected.ai_fraud_type}</span> ({Math.round(selected.ai_confidence * 100)}%)
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">Crime Additional Information</div>
                <div className="text-xs text-slate-300 bg-navy-900 border border-navy-700 rounded-xl p-3 leading-relaxed">
                  {selected.crime_additional_info}
                </div>
              </div>

              {selected.suspect_details && (
                <div className="space-y-1.5">
                  <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">Suspect Details Field</div>
                  <div className="text-xs text-slate-300 bg-navy-900 border border-navy-700 rounded-xl p-3 font-mono">
                    {selected.suspect_details}
                  </div>
                </div>
              )}

              <div className="space-y-2">
                <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                  Extracted Indicators ({selected.indicators.length})
                </div>
                <div className="flex flex-wrap gap-2">
                  {selected.indicators.map((ind) => (
                    <div
                      key={`${ind.id}-${ind.source_field}`}
                      className="rounded-lg bg-navy-800 border border-navy-600 px-2.5 py-1.5 text-[11px] flex items-center gap-1.5"
                    >
                      <Badge tone={IND_TONE[ind.type] || 'slate'}>{ind.type}</Badge>
                      <span className="font-mono text-slate-100">{ind.defanged_value || ind.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
