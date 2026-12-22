import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Download,
  FileText,
  Scale,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../api';
import { DraftNotice, Website } from '../types';
import { Badge, riskTone, statusTone } from '../components/Badge';

const WEBSITE_TYPE_OPTIONS = [
  'Phishing website',
  'Fake website',
  'Impersonation website',
  'Fake government website',
  'Fake banking/financial website',
  'Fake investment/trading website',
  'Fake loan website',
  'Fake job/recruitment website',
  'Fake e-commerce/shopping website',
  'Fake customer-care/support website',
  'Fake service-provider website',
  'Fake social-media/login page',
  'Malware/malicious download website',
  'Scam/fraud landing page',
  'Gambling/betting-related website',
  'Illegal content website',
  'Fraudulent payment website',
  'Cryptocurrency/virtual-asset scam website',
  'Other cyber-fraud website',
  'Suspicious website – category undetermined',
  'Benign/legitimate website',
];

export function InvestigationReports() {
  const [websites, setWebsites] = useState<Website[]>([]);
  const [notices, setNotices] = useState<DraftNotice[]>([]);
  const [selected, setSelected] = useState<Website | null>(null);
  const [vStatus, setVStatus] = useState('Confirmed');
  const [vCategory, setVCategory] = useState('');
  const [vRemarks, setVRemarks] = useState('');
  const [intermediaryType, setIntermediaryType] = useState('Domain Registrar');
  const [intermediaryName, setIntermediaryName] = useState('Registrar Nodal Officer');
  const [msg, setMsg] = useState('');

  const load = async () => {
    const [ws, ns] = await Promise.all([api.websites(), api.notices()]);
    setWebsites(ws);
    setNotices(ns);
    if (selected) {
      const updated = ws.find((x: Website) => x.id === selected.id) || ws[0];
      setSelected(updated || null);
    } else if (ws.length > 0) {
      setSelected(ws[0]);
      setVCategory(ws[0].verified_website_type || ws[0].ai_website_type);
      setVRemarks(ws[0].reviewer_remarks || '');
    }
  };

  useEffect(() => {
    load();
  }, []);

  const pickSite = (w: Website) => {
    setSelected(w);
    setVCategory(w.verified_website_type || w.ai_website_type);
    setVRemarks(w.reviewer_remarks || '');
    setMsg('');
  };

  const handleVerify = async () => {
    if (!selected) return;
    try {
      await api.verifyWebsite(selected.id, {
        verification_status: vStatus,
        verified_website_type: vCategory,
        verified_fraud_type: vCategory,
        reviewer_remarks: vRemarks,
        confirmed_red_flags: selected.website_risk.triggered_flags.map((f) => f.id),
      });
      setMsg(`Saved human verification (${vStatus}) for ${selected.domain}.`);
      await load();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    }
  };

  const handleCreateNotice = async () => {
    if (!selected) return;
    try {
      const n = await api.createNotice({
        website_id: selected.id,
        intermediary_type: intermediaryType,
        intermediary_name: intermediaryName,
        custom_notes: vRemarks,
      });
      setMsg(`Generated watermarked DRAFT Section 79(3)(b) notice ${n.id} (DOCX + PDF).`);
      await load();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    }
  };

  const handleApproveNotice = async (id: string, status: string) => {
    try {
      await api.approveNotice(id, { status, remarks: `Marked ${status} in UI.` });
      setMsg(`Notice ${id} updated to ${status}.`);
      await load();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    }
  };

  return (
    <div className="space-y-5">
      {/* Export Bar */}
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-sm font-semibold text-white">Consolidated 24-Field Output &amp; Section 79(3)(b) Notices</div>
          <div className="text-xs text-slate-400">Mandatory human verification before enforcement drafts leave DRAFT status.</div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a href="/api/exports/consolidated.csv" className="px-3 py-1.5 rounded-lg bg-navy-700 hover:bg-navy-600 text-xs text-slate-100 flex items-center gap-1.5">
            <Download className="w-3.5 h-3.5 text-sky-400" /> CSV
          </a>
          <a href="/api/exports/consolidated.xlsx" className="px-3 py-1.5 rounded-lg bg-navy-700 hover:bg-navy-600 text-xs text-slate-100 flex items-center gap-1.5">
            <Download className="w-3.5 h-3.5 text-emerald-400" /> XLSX
          </a>
          <a href="/api/exports/consolidated.json" target="_blank" rel="noreferrer" className="px-3 py-1.5 rounded-lg bg-navy-700 hover:bg-navy-600 text-xs text-slate-100 flex items-center gap-1.5">
            <Download className="w-3.5 h-3.5 text-indigo-400" /> Evidence Manifest JSON
          </a>
        </div>
      </div>

      {msg && (
        <div className="rounded-xl bg-sky-500/10 border border-sky-500/30 px-4 py-2.5 text-xs text-sky-200 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-sky-400 shrink-0" />
          <span>{msg}</span>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Website List */}
        <div className="xl:col-span-5 glass-panel rounded-2xl overflow-hidden">
          <div className="p-4 border-b border-navy-700 text-sm font-semibold text-white">
            Analyzed Websites ({websites.length})
          </div>
          <div className="max-h-[580px] overflow-y-auto divide-y divide-navy-700/70">
            {websites.map((w) => {
              const active = selected?.id === w.id;
              return (
                <button
                  key={w.id}
                  onClick={() => pickSite(w)}
                  className={`w-full text-left px-4 py-3 transition ${active ? 'bg-sky-500/12' : 'hover:bg-navy-800/60'}`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-white truncate">{w.domain}</span>
                    <Badge tone={riskTone(w.website_risk.risk_level)}>
                      {w.website_risk.red_flag_percentage}% {w.website_risk.risk_level}
                    </Badge>
                  </div>
                  <div className="flex items-center gap-1.5 mt-1.5 flex-wrap">
                    <Badge tone={statusTone(w.blacklist_status)}>{w.blacklist_status}</Badge>
                    <Badge tone={statusTone(w.human_verification)}>{w.human_verification}</Badge>
                    {w.lookalike?.is_lookalike && <Badge tone="violet">Look-Alike</Badge>}
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Website Risk + Payment Risk + Human Verification + Notice Builder */}
        <div className="xl:col-span-7 space-y-5">
          {selected && (
            <div className="glass-panel rounded-2xl p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="font-mono text-lg font-bold text-white">{selected.domain}</div>
                  <div className="text-xs text-slate-400">
                    HTTP {selected.http_status} • {selected.access_status} • Status: {selected.domain_status} • Complaints: {selected.complaint_ids.join(', ')}
                  </div>
                </div>
                <Badge tone={riskTone(selected.website_risk.risk_level)} className="text-xs px-3 py-1">
                  {selected.website_risk.num_red_flags}/{selected.website_risk.num_applicable_criteria} Flags • {selected.website_risk.red_flag_percentage}%
                </Badge>
              </div>

              {/* Payment Risk 11-Row Summary */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
                <div className="rounded-xl bg-navy-900 border border-navy-700 p-2.5">
                  <div className="text-[10px] text-slate-400">Payment Risk</div>
                  <div className="font-mono font-bold text-amber-300 mt-0.5">{selected.payment_risk.payment_risk_percentage}%</div>
                </div>
                <div className="rounded-xl bg-navy-900 border border-navy-700 p-2.5">
                  <div className="text-[10px] text-slate-400">Gateway</div>
                  <div className="font-medium text-white mt-0.5 truncate">{selected.payment_risk.payment_gateway_status}</div>
                </div>
                <div className="rounded-xl bg-navy-900 border border-navy-700 p-2.5">
                  <div className="text-[10px] text-slate-400">Anonymous / Susp.</div>
                  <div className="font-medium text-white mt-0.5">{selected.payment_risk.anonymous_payment_indicator} / {selected.payment_risk.suspicious_payment_indicator}</div>
                </div>
                <div className="rounded-xl bg-navy-900 border border-navy-700 p-2.5">
                  <div className="text-[10px] text-slate-400">Enrichment</div>
                  <div className="font-mono text-sky-300 mt-0.5 truncate">{selected.domain_intel.availability || selected.enrichment_mode}</div>
                </div>
              </div>

              {/* Triggered Flags */}
              <div className="space-y-1.5">
                <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                  Triggered Red Flags ({selected.website_risk.triggered_flags.length})
                </div>
                <div className="max-h-36 overflow-y-auto space-y-1.5 pr-1">
                  {selected.website_risk.triggered_flags.length === 0 ? (
                    <div className="text-xs text-emerald-300 bg-emerald-500/10 border border-emerald-500/25 rounded-lg p-2.5">
                      No red flags triggered (benign / whitelisted control site).
                    </div>
                  ) : (
                    selected.website_risk.triggered_flags.map((f) => (
                      <div key={f.id} className="rounded-lg bg-navy-900 border border-navy-700 px-3 py-2 text-xs flex items-start justify-between gap-2">
                        <div>
                          <span className="font-mono text-rose-300 font-semibold mr-1.5">{f.id}</span>
                          <span className="text-white font-medium">{f.name}</span>
                          <div className="text-slate-400 text-[11px] mt-0.5">{f.reason}</div>
                        </div>
                        <span className="font-mono text-[11px] text-amber-300 shrink-0">+{f.weight}</span>
                      </div>
                    ))
                  )}
                </div>
              </div>

              {/* Human Verification Gate */}
              <div className="border-t border-navy-700 pt-4 space-y-3">
                <div className="text-xs font-semibold text-emerald-300 flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4" /> Human Verification &amp; Classification Override
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <select
                    value={vStatus}
                    onChange={(e) => setVStatus(e.target.value)}
                    className="rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white"
                  >
                    <option>Confirmed</option>
                    <option>Modified</option>
                    <option>Rejected</option>
                    <option>Requires Further Examination</option>
                    <option>Benign/False Positive</option>
                  </select>
                  <select
                    value={vCategory}
                    onChange={(e) => setVCategory(e.target.value)}
                    className="rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white"
                  >
                    {WEBSITE_TYPE_OPTIONS.map((t) => (
                      <option key={t} value={t}>{t}</option>
                    ))}
                  </select>
                </div>
                <input
                  value={vRemarks}
                  onChange={(e) => setVRemarks(e.target.value)}
                  placeholder="Officer remarks / justification..."
                  className="w-full rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white"
                />
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={handleVerify}
                    className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium"
                  >
                    Save Human Verification
                  </button>
                  <select
                    value={intermediaryType}
                    onChange={(e) => setIntermediaryType(e.target.value)}
                    className="rounded-lg bg-navy-900 border border-navy-600 px-2.5 py-2 text-xs text-white"
                  >
                    <option>Domain Registrar</option>
                    <option>Hosting Provider</option>
                    <option>Social Media Platform</option>
                    <option>Payment Service Provider</option>
                  </select>
                  <input
                    value={intermediaryName}
                    onChange={(e) => setIntermediaryName(e.target.value)}
                    className="rounded-lg bg-navy-900 border border-navy-600 px-2.5 py-2 text-xs text-white flex-1 min-w-[140px]"
                  />
                  <button
                    onClick={handleCreateNotice}
                    className="px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-medium flex items-center gap-1.5"
                  >
                    <Scale className="w-3.5 h-3.5" /> Draft Sec 79(3)(b)
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Draft Notices List */}
          <div className="glass-panel rounded-2xl p-5 space-y-3">
            <div className="text-sm font-semibold text-white flex items-center gap-2">
              <FileText className="w-4 h-4 text-sky-400" /> Draft Section 79(3)(b) Notices ({notices.length})
            </div>
            <div className="space-y-2.5">
              {notices.map((n) => (
                <div key={n.id} className="rounded-xl bg-navy-900 border border-navy-700 p-3.5 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono text-xs font-bold text-white">{n.id}</span>
                      <span className="font-mono text-xs text-sky-300">{n.domain}</span>
                      <Badge tone={statusTone(n.notice_status)}>{n.notice_status}</Badge>
                    </div>
                    <div className="text-[11px] text-slate-400 mt-1">
                      {n.intermediary_type}: {n.intermediary_name} • Rule Hash: <span className="font-mono">{n.rule_version_hash}</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <a
                      href={`/api/notices/${n.id}/download/docx`}
                      className="px-2.5 py-1.5 rounded-lg bg-indigo-600/20 hover:bg-indigo-600/35 border border-indigo-500/40 text-indigo-200 text-xs font-medium"
                    >
                      DOCX
                    </a>
                    <a
                      href={`/api/notices/${n.id}/download/pdf`}
                      className="px-2.5 py-1.5 rounded-lg bg-rose-600/20 hover:bg-rose-600/35 border border-rose-500/40 text-rose-200 text-xs font-medium"
                    >
                      PDF
                    </a>
                    {n.notice_status === 'DRAFT' && (
                      <button
                        onClick={() => handleApproveNotice(n.id, 'Approved')}
                        className="px-2.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium"
                      >
                        Approve
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
