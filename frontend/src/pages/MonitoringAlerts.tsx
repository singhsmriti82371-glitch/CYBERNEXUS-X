import React, { useEffect, useState } from 'react';
import { BellRing, Check, Download, Play, Zap } from 'lucide-react';
import { api } from '../api';
import { Badge, riskTone, statusTone } from '../components/Badge';

export function MonitoringAlerts() {
  const [data, setData] = useState<{ alerts: any[]; snapshots: any[]; supported_change_types: string[] }>({
    alerts: [],
    snapshots: [],
    supported_change_types: [],
  });
  const [msg, setMsg] = useState('');

  const load = async () => {
    setData(await api.monitoring());
  };

  useEffect(() => {
    load();
  }, []);

  const runCheck = async (simulate: boolean) => {
    const res = await api.runMonitoring({ simulate_drift: simulate });
    setMsg(`Checked ${res.checked_domains} domain(s) • ${res.new_alerts} new drift alert(s) detected.`);
    await load();
  };

  const ack = async (id: string) => {
    await api.ackAlert(id);
    await load();
  };

  return (
    <div className="space-y-5">
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-sm font-semibold text-white">Periodic Domain &amp; Infrastructure Monitoring</div>
          <div className="text-xs text-slate-400">Tracks all 11 drift vectors passively with CSV/XLSX alert export</div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => runCheck(false)}
            className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-medium flex items-center gap-1.5"
          >
            <Play className="w-3.5 h-3.5" /> Run Re-Check
          </button>
          <button
            onClick={() => runCheck(true)}
            className="px-3 py-1.5 rounded-lg bg-amber-600/20 hover:bg-amber-600/35 border border-amber-500/40 text-amber-200 text-xs font-medium flex items-center gap-1.5"
          >
            <Zap className="w-3.5 h-3.5" /> Simulate Drift Demo
          </button>
          <a href="/api/exports/alerts.csv" className="px-3 py-1.5 rounded-lg bg-navy-700 hover:bg-navy-600 text-xs text-slate-200 flex items-center gap-1.5">
            <Download className="w-3.5 h-3.5" /> CSV
          </a>
          <a href="/api/exports/alerts.xlsx" className="px-3 py-1.5 rounded-lg bg-navy-700 hover:bg-navy-600 text-xs text-slate-200 flex items-center gap-1.5">
            <Download className="w-3.5 h-3.5" /> XLSX
          </a>
        </div>
      </div>

      {msg && <div className="rounded-xl bg-sky-500/10 border border-sky-500/30 px-4 py-2.5 text-xs text-sky-200">{msg}</div>}

      <div className="flex flex-wrap gap-1.5">
        {data.supported_change_types.map((ct) => (
          <Badge key={ct} tone="slate">{ct}</Badge>
        ))}
      </div>

      <div className="glass-panel rounded-2xl overflow-hidden">
        <div className="p-4 border-b border-navy-700 flex items-center gap-2 text-sm font-semibold text-white">
          <BellRing className="w-4 h-4 text-orange-400" /> Change Alert Feed ({data.alerts.length})
        </div>
        <div className="divide-y divide-navy-700/70">
          {data.alerts.length === 0 ? (
            <div className="text-xs text-slate-400 py-10 text-center">No change alerts yet. Click Simulate Drift Demo to see instant detection.</div>
          ) : (
            data.alerts.map((a) => (
              <div key={a.id} className="px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-xs font-bold text-white">{a.domain}</span>
                    <Badge tone={riskTone(a.severity)}>{a.severity}</Badge>
                    <Badge tone="indigo">{a.change_type}</Badge>
                    <span className="text-[11px] text-slate-500 font-mono">{a.detected_at}</span>
                  </div>
                  <div className="text-xs text-slate-300">{a.summary}</div>
                </div>
                {a.acknowledged ? (
                  <Badge tone={statusTone('Confirmed')}>Acknowledged</Badge>
                ) : (
                  <button
                    onClick={() => ack(a.id)}
                    className="px-3 py-1 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/35 border border-emerald-500/40 text-emerald-200 text-xs font-medium flex items-center gap-1"
                  >
                    <Check className="w-3 h-3" /> Acknowledge
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
