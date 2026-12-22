import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  BellRing,
  CheckCircle2,
  Database,
  FileSearch,
  Globe2,
  Link2,
  ShieldCheck,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api';
import { Badge, riskTone, statusTone } from '../components/Badge';

const RISK_COLORS: Record<string, string> = {
  Low: '#10b981',
  Medium: '#f59e0b',
  High: '#f97316',
  Critical: '#f43f5e',
};

const BAR_COLORS = ['#38bdf8', '#6366f1', '#10b981', '#f59e0b', '#f97316', '#f43f5e', '#a855f7', '#14b8a6'];

export function CommandCentre({
  onNavigate,
  health,
}: {
  onNavigate: (tab: string) => void;
  health: any;
}) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState('');

  const load = async () => {
    setLoading(true);
    setErr('');
    try {
      const res = await api.dashboard();
      setData(res);
    } catch (e: any) {
      setErr(e.message || 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading && !data) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 animate-pulse">
        {Array.from({ length: 8 }).map((_, i) => (
          <div key={i} className="h-28 rounded-2xl bg-navy-800/70 border border-navy-700" />
        ))}
      </div>
    );
  }

  if (err) {
    return (
      <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-6 text-rose-200">
        <div className="font-semibold">Unable to reach CYBERNEXUS X backend</div>
        <div className="text-sm text-rose-300/90 mt-1">{err}</div>
        <button
          onClick={load}
          className="mt-4 px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-xs font-medium"
        >
          Retry
        </button>
      </div>
    );
  }

  const k = data.kpis;
  const kpiCards = [
    { label: 'NCRP Complaints', value: k.total_complaints, sub: `₹${(k.total_claimed_loss / 100000).toFixed(2)}L reported loss`, icon: FileSearch, tone: 'text-sky-400', tab: 'complaints' },
    { label: 'Extracted Indicators', value: k.total_indicators, sub: `${k.connected_relationships} typed graph links`, icon: Link2, tone: 'text-indigo-400', tab: 'graph' },
    { label: 'High / Critical Sites', value: k.high_critical_sites, sub: `of ${k.analyzed_websites} analyzed websites`, icon: Globe2, tone: 'text-rose-400', tab: 'reports' },
    { label: 'Pending Officer Review', value: k.pending_verifications, sub: 'Human gate required', icon: AlertTriangle, tone: 'text-amber-400', tab: 'reports' },
    { label: 'Verified Evidence', value: k.verified_evidence, sub: 'SHA-256 chain of custody', icon: ShieldCheck, tone: 'text-emerald-400', tab: 'evidence' },
    { label: 'Active Drift Alerts', value: k.open_alerts, sub: `${k.draft_notices} draft Sec 79(3)(b) notices`, icon: BellRing, tone: 'text-orange-400', tab: 'monitoring' },
  ];

  return (
    <div className="space-y-6">
      {/* System Health Strip */}
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3 flex-wrap">
          <Badge tone={data.offline_mode ? 'amber' : 'emerald'}>
            <Activity className="w-3 h-3" />
            {data.offline_mode ? 'LOCAL_ONLY (Air-Gap Safe)' : 'LIVE_PASSIVE Mode'}
          </Badge>
          <Badge tone={health?.ollama?.online ? 'emerald' : 'sky'}>
            Ollama: {health?.ollama?.online ? health.ollama.configured_model : 'Deterministic NLP Fallback'}
          </Badge>
          <Badge tone="indigo">
            <Database className="w-3 h-3" /> Dual-Mode DB Ready
          </Badge>
          <Badge tone="slate">Rule Hash: {health?.rule_version_hash || '—'}</Badge>
        </div>
        <div className="text-[11px] text-slate-400 flex items-center gap-1.5">
          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
          Zero private-account access • Zero auto-blocking • Human approval enforced
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        {kpiCards.map((c) => {
          const Icon = c.icon;
          return (
            <button
              key={c.label}
              onClick={() => onNavigate(c.tab)}
              className="glass-panel rounded-2xl p-5 text-left hover:border-sky-500/40 hover:shadow-glow transition group"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400 uppercase tracking-wider">
                  {c.label}
                </span>
                <Icon className={`w-4 h-4 ${c.tone}`} />
              </div>
              <div className="mt-2.5 flex items-baseline justify-between">
                <span className="text-3xl font-bold text-white tracking-tight font-mono">
                  {c.value}
                </span>
                <ArrowUpRight className="w-4 h-4 text-slate-500 group-hover:text-sky-400 transition" />
              </div>
              <div className="mt-1.5 text-xs text-slate-400">{c.sub}</div>
            </button>
          );
        })}
      </div>

      {/* Analytics Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="glass-panel rounded-2xl p-5">
          <h3 className="text-sm font-semibold text-white">Website Risk Distribution</h3>
          <p className="text-xs text-slate-400 mt-0.5">Weighted red-flag scoring across analyzed domains</p>
          <div className="h-56 mt-4">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.risk_distribution}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={80}
                  paddingAngle={4}
                >
                  {data.risk_distribution.map((entry: any) => (
                    <Cell key={entry.name} fill={RISK_COLORS[entry.name] || '#64748b'} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ background: '#0b1626', border: '1px solid #1e3554', borderRadius: 10, fontSize: 12 }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="flex flex-wrap gap-3 justify-center mt-2">
            {data.risk_distribution.map((r: any) => (
              <div key={r.name} className="flex items-center gap-1.5 text-xs text-slate-300">
                <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: RISK_COLORS[r.name] }} />
                {r.name}: <span className="font-mono font-semibold text-white">{r.value}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5 lg:col-span-2">
          <h3 className="text-sm font-semibold text-white">Top Fraud Categories & Payment Modes</h3>
          <p className="text-xs text-slate-400 mt-0.5">Detected passively from NCRP complaints & captured pages</p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
            <div className="h-56">
              <div className="text-[11px] uppercase tracking-wider text-slate-400 mb-2">Fraud Categories</div>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.fraud_categories} layout="vertical" margin={{ left: 0, right: 12 }}>
                  <XAxis type="number" hide />
                  <YAxis type="category" dataKey="name" width={135} tick={{ fill: '#cbd5e1', fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: '#0b1626', border: '1px solid #1e3554', borderRadius: 8, fontSize: 12 }} />
                  <Bar dataKey="value" radius={[0, 6, 6, 0]}>
                    {data.fraud_categories.map((_: any, idx: number) => (
                      <Cell key={idx} fill={BAR_COLORS[idx % BAR_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="h-56">
              <div className="text-[11px] uppercase tracking-wider text-slate-400 mb-2">Payment Modes Observed</div>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.payment_modes} layout="vertical" margin={{ left: 0, right: 12 }}>
                  <XAxis type="number" hide />
                  <YAxis type="category" dataKey="name" width={135} tick={{ fill: '#cbd5e1', fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: '#0b1626', border: '1px solid #1e3554', borderRadius: 8, fontSize: 12 }} />
                  <Bar dataKey="value" radius={[0, 6, 6, 0]} fill="#38bdf8" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </div>

      {/* Verification Queue & Alerts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="glass-panel rounded-2xl p-5">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-semibold text-white">Pending Human Verification Queue</h3>
              <p className="text-xs text-slate-400">AI recommendations requiring officer sign-off</p>
            </div>
            <button
              onClick={() => onNavigate('reports')}
              className="text-xs text-sky-400 hover:text-sky-300 font-medium"
            >
              Open Reports →
            </button>
          </div>
          <div className="space-y-2.5">
            {data.pending_queue.length === 0 ? (
              <div className="text-xs text-slate-400 py-6 text-center">All websites verified.</div>
            ) : (
              data.pending_queue.map((item: any) => (
                <div
                  key={item.id}
                  onClick={() => onNavigate('reports')}
                  className="flex items-center justify-between rounded-xl bg-navy-800/80 border border-navy-700 hover:border-sky-500/40 px-3.5 py-2.5 cursor-pointer transition"
                >
                  <div className="min-w-0">
                    <div className="text-sm font-mono text-white truncate">{item.domain}</div>
                    <div className="text-xs text-slate-400 truncate">{item.ai_fraud_type}</div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="text-xs font-mono text-slate-300">{item.red_flag_percentage}%</span>
                    <Badge tone={riskTone(item.risk_level)}>{item.risk_level}</Badge>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-semibold text-white">Recent Drift & Monitoring Alerts</h3>
              <p className="text-xs text-slate-400">IP, DNS, SSL, UPI/gateway & blacklist changes</p>
            </div>
            <button
              onClick={() => onNavigate('monitoring')}
              className="text-xs text-sky-400 hover:text-sky-300 font-medium"
            >
              Monitor →
            </button>
          </div>
          <div className="space-y-2.5">
            {data.recent_alerts.length === 0 ? (
              <div className="text-xs text-slate-400 py-6 text-center">No drift alerts detected.</div>
            ) : (
              data.recent_alerts.map((a: any) => (
                <div
                  key={a.id}
                  className="rounded-xl bg-navy-800/80 border border-navy-700 px-3.5 py-2.5 flex items-start justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono text-sky-300">{a.domain}</span>
                      <Badge tone={riskTone(a.severity)}>{a.change_type}</Badge>
                    </div>
                    <div className="text-xs text-slate-400 mt-1 line-clamp-2">{a.summary}</div>
                  </div>
                  <Badge tone={statusTone(a.acknowledged ? 'Confirmed' : 'Pending')}>
                    {a.acknowledged ? 'Ack' : 'New'}
                  </Badge>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
