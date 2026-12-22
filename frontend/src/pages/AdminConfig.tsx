import React, { useEffect, useState } from 'react';
import { Plus, Shield, SlidersHorizontal } from 'lucide-react';
import { api } from '../api';
import { AuditLog, Rule } from '../types';
import { Badge } from '../components/Badge';

export function AdminConfig() {
  const [cfg, setCfg] = useState<any>(null);
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [msg, setMsg] = useState('');
  const [newRule, setNewRule] = useState({ rule_group: 'payment', name: '', description: '', weight: 10, keywords: '' });
  const [newCat, setNewCat] = useState('');

  const load = async () => {
    const [c, l] = await Promise.all([api.config(), api.auditLogs()]);
    setCfg(c);
    setLogs(l);
  };

  useEffect(() => {
    load();
  }, []);

  const toggleRule = async (r: Rule) => {
    try {
      await api.updateRule(r.id, { enabled: !r.enabled });
      setMsg(`Rule ${r.id} ${!r.enabled ? 'enabled' : 'disabled'}.`);
      await load();
    } catch (e: any) {
      setMsg(`Permission note: ${e.message}`);
    }
  };

  const addRule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newRule.name.trim()) return;
    try {
      const res = await api.createRule({
        rule_group: newRule.rule_group,
        name: newRule.name,
        description: newRule.description || newRule.name,
        weight: Number(newRule.weight),
        keywords: newRule.keywords.split(',').map((k) => k.trim()).filter(Boolean),
      });
      setMsg(`Added custom rule ${res.id} (New rule-version hash: ${res.rule_version_hash}).`);
      setNewRule({ rule_group: 'payment', name: '', description: '', weight: 10, keywords: '' });
      await load();
    } catch (e: any) {
      setMsg(`Permission note: ${e.message}`);
    }
  };

  const addCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCat.trim()) return;
    try {
      await api.createCategory({ name: newCat.trim() });
      setMsg(`Added fraud category '${newCat.trim()}'.`);
      setNewCat('');
      await load();
    } catch (e: any) {
      setMsg(`Permission note: ${e.message}`);
    }
  };

  if (!cfg) return null;

  return (
    <div className="space-y-5">
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <SlidersHorizontal className="w-5 h-5 text-sky-400" />
          <div>
            <div className="text-sm font-semibold text-white">No-Code Rules, Categories, Weights &amp; Blacklists</div>
            <div className="text-xs text-slate-400">Switch role to <span className="text-indigo-300 font-semibold">Approving Officer</span> in the header to edit rules &amp; thresholds.</div>
          </div>
        </div>
        <Badge tone="indigo" className="font-mono">Rule Version Hash: {cfg.rule_version_hash}</Badge>
      </div>

      {msg && <div className="rounded-xl bg-sky-500/10 border border-sky-500/30 px-4 py-2.5 text-xs text-sky-200">{msg}</div>}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Add Rule + Add Category */}
        <div className="xl:col-span-5 space-y-5">
          <form onSubmit={addRule} className="glass-panel rounded-2xl p-5 space-y-3">
            <div className="text-sm font-semibold text-white flex items-center gap-1.5">
              <Plus className="w-4 h-4 text-sky-400" /> Add Custom Red-Flag Rule
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <select
                value={newRule.rule_group}
                onChange={(e) => setNewRule({ ...newRule, rule_group: e.target.value })}
                className="rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white"
              >
                <option value="payment">Payment Red Flag</option>
                <option value="website_content">Website Content</option>
                <option value="domain_infra">Domain &amp; Infra</option>
                <option value="correlation">Correlation</option>
              </select>
              <input
                type="number"
                min={1}
                max={50}
                value={newRule.weight}
                onChange={(e) => setNewRule({ ...newRule, weight: Number(e.target.value) })}
                placeholder="Weight"
                className="rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white font-mono"
              />
            </div>
            <input
              value={newRule.name}
              onChange={(e) => setNewRule({ ...newRule, name: e.target.value })}
              placeholder="Rule name (e.g. Digital arrest coercion phrase)"
              className="w-full rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white"
            />
            <input
              value={newRule.keywords}
              onChange={(e) => setNewRule({ ...newRule, keywords: e.target.value })}
              placeholder="Keywords (comma-separated)"
              className="w-full rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white"
            />
            <button type="submit" className="w-full py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-medium">
              Add Rule (No Code Changes)
            </button>
          </form>

          <form onSubmit={addCategory} className="glass-panel rounded-2xl p-5 space-y-3">
            <div className="text-sm font-semibold text-white">Add Fraud Category ({cfg.categories.length} total)</div>
            <div className="flex gap-2">
              <input
                value={newCat}
                onChange={(e) => setNewCat(e.target.value)}
                placeholder="e.g. Deepfake Video Extortion"
                className="flex-1 rounded-lg bg-navy-900 border border-navy-600 px-3 py-2 text-xs text-white"
              />
              <button type="submit" className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium">
                Add
              </button>
            </div>
          </form>

          <div className="glass-panel rounded-2xl p-5 space-y-2.5">
            <div className="text-sm font-semibold text-white flex items-center gap-1.5">
              <Shield className="w-4 h-4 text-emerald-400" /> Authorised Blacklist Sources ({cfg.blacklist_sources.length})
            </div>
            {cfg.blacklist_sources.map((b: any) => (
              <div key={b.id} className="rounded-lg bg-navy-900 border border-navy-700 px-3 py-2 text-xs flex items-center justify-between">
                <div>
                  <div className="text-white font-medium">{b.name}</div>
                  <div className="text-[11px] text-slate-400">{b.source_type} • Reliability: {b.reliability}</div>
                </div>
                <Badge tone="emerald">{b.domains.length} entries</Badge>
              </div>
            ))}
          </div>
        </div>

        {/* Active Rules Table + Audit Logs */}
        <div className="xl:col-span-7 space-y-5">
          <div className="glass-panel rounded-2xl overflow-hidden">
            <div className="p-4 border-b border-navy-700 text-sm font-semibold text-white">
              Active Scoring Rules ({cfg.rules.length})
            </div>
            <div className="max-h-72 overflow-y-auto divide-y divide-navy-700/70">
              {cfg.rules.map((r: Rule) => (
                <div key={r.id} className="px-4 py-2.5 flex items-center justify-between gap-3 text-xs">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sky-300 font-semibold">{r.id}</span>
                      <span className="text-white truncate">{r.name}</span>
                      <Badge tone="slate">{r.rule_group}</Badge>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="font-mono text-amber-300">w={r.weight}</span>
                    <button
                      onClick={() => toggleRule(r)}
                      className={`px-2.5 py-1 rounded-md text-[11px] font-medium border ${
                        r.enabled
                          ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                          : 'bg-slate-600/20 text-slate-400 border-slate-600'
                      }`}
                    >
                      {r.enabled ? 'ON' : 'OFF'}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="glass-panel rounded-2xl overflow-hidden">
            <div className="p-4 border-b border-navy-700 text-sm font-semibold text-white">
              Immutable Audit Ledger ({logs.length})
            </div>
            <div className="max-h-60 overflow-y-auto divide-y divide-navy-700/70">
              {logs.map((l) => (
                <div key={l.id} className="px-4 py-2 text-[11px] flex items-start justify-between gap-3">
                  <div>
                    <span className="font-mono text-indigo-300 font-semibold">{l.action}</span>
                    <span className="text-slate-400 ml-2">{l.actor} ({l.role})</span>
                    <div className="text-slate-300 mt-0.5">{l.details}</div>
                  </div>
                  <span className="font-mono text-slate-500 shrink-0">{l.timestamp_utc.slice(11, 19)}Z</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
