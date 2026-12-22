import React, { useEffect, useState } from 'react';
import {
  Activity,
  BellRing,
  FileSearch,
  FileText,
  LayoutDashboard,
  Network,
  Shield,
  ShieldCheck,
  SlidersHorizontal,
  Users,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { api, setActorContext } from './api';
import { Role } from './types';
import { CommandCentre } from './pages/CommandCentre';
import { ComplaintExplorer } from './pages/ComplaintExplorer';
import { SocialIdentityExplorer } from './pages/SocialIdentityExplorer';
import { FraudIntelligenceGraph } from './pages/FraudIntelligenceGraph';
import { EvidenceVault } from './pages/EvidenceVault';
import { InvestigationReports } from './pages/InvestigationReports';
import { MonitoringAlerts } from './pages/MonitoringAlerts';
import { AdminConfig } from './pages/AdminConfig';

const NAV = [
  { id: 'command', label: 'Command Centre', icon: LayoutDashboard },
  { id: 'complaints', label: 'Complaint Explorer', icon: FileSearch },
  { id: 'social', label: 'Social Identity', icon: Users },
  { id: 'graph', label: 'Intelligence Graph', icon: Network },
  { id: 'evidence', label: 'Evidence Vault', icon: ShieldCheck },
  { id: 'reports', label: 'Reports & Notices', icon: FileText },
  { id: 'monitoring', label: 'Monitoring & Alerts', icon: BellRing },
  { id: 'admin', label: 'Rules & Audit', icon: SlidersHorizontal },
];

const ROLES: Role[] = ['Analyst', 'Senior Investigator', 'Approving Officer', 'Auditor'];

export default function App() {
  const [tab, setTab] = useState('command');
  const [role, setRole] = useState<Role>('Senior Investigator');
  const [health, setHealth] = useState<any>(null);
  const [offlineMode, setOfflineMode] = useState(true);
  const [graphQuery, setGraphQuery] = useState('');

  const loadHealth = async () => {
    try {
      const h = await api.health();
      setHealth(h);
      setOfflineMode(h.offline_mode);
    } catch {
      // backend may still be starting
    }
  };

  useEffect(() => {
    loadHealth();
  }, []);

  const handleRoleChange = (nextRole: Role) => {
    setRole(nextRole);
    setActorContext(`Officer (${nextRole})`, nextRole);
  };

  const toggleOffline = async () => {
    const next = !offlineMode;
    setOfflineMode(next);
    try {
      await api.setMode(next);
      await loadHealth();
    } catch {
      setOfflineMode(!next);
    }
  };

  const activeNav = NAV.find((n) => n.id === tab);

  return (
    <div className="min-h-screen flex bg-navy-900 text-slate-100 grid-backdrop">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 bg-navy-950/95 border-r border-navy-700/80 flex flex-col">
        <div className="px-5 py-5 border-b border-navy-700/70">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-sky-500 to-indigo-600 flex items-center justify-center shadow-glow">
              <Shield className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="text-sm font-extrabold tracking-wide text-white">
                CYBERNEXUS <span className="text-sky-400">X</span>
              </div>
              <div className="text-[10px] text-slate-400 uppercase tracking-widest">
                Cyber Patrolling AI
              </div>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV.map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-medium transition ${
                  active
                    ? 'bg-gradient-to-r from-sky-500/20 to-indigo-500/10 text-sky-300 border border-sky-500/35 shadow-sm'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-navy-800/80 border border-transparent'
                }`}
              >
                <Icon className={`w-4 h-4 ${active ? 'text-sky-400' : 'text-slate-500'}`} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-navy-700/70 space-y-2">
          <div className="rounded-xl bg-navy-850 border border-navy-700 p-3 text-[11px] space-y-1">
            <div className="flex items-center gap-1.5 text-emerald-300 font-semibold">
              <Activity className="w-3.5 h-3.5" /> Compliance-First Active
            </div>
            <div className="text-slate-400 leading-snug">
              Local-first storage • Passive inspection • Mandatory human approval
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Bar */}
        <header className="h-16 px-6 border-b border-navy-700/80 bg-navy-950/80 backdrop-blur-md flex items-center justify-between gap-4 sticky top-0 z-30">
          <div>
            <h1 className="text-base font-bold text-white tracking-tight">
              {activeNav?.label}
            </h1>
            <p className="text-[11px] text-slate-400">
              One complaint. Multiple digital clues. A connected intelligence network.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={toggleOffline}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border flex items-center gap-1.5 transition ${
                offlineMode
                  ? 'bg-amber-500/15 text-amber-300 border-amber-500/35 hover:bg-amber-500/25'
                  : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35 hover:bg-emerald-500/25'
              }`}
              title="Toggle honest Offline Local-Only vs Live Passive mode"
            >
              {offlineMode ? <WifiOff className="w-3.5 h-3.5" /> : <Wifi className="w-3.5 h-3.5" />}
              {offlineMode ? 'Local-Only Mode' : 'Live Passive Mode'}
            </button>

            <div className="flex items-center gap-2 bg-navy-850 border border-navy-600 rounded-lg px-2.5 py-1">
              <span className="text-[10px] uppercase tracking-wider text-slate-400">Role</span>
              <select
                value={role}
                onChange={(e) => handleRoleChange(e.target.value as Role)}
                className="bg-transparent text-xs font-semibold text-sky-300 focus:outline-none cursor-pointer"
              >
                {ROLES.map((r) => (
                  <option key={r} value={r} className="bg-navy-900 text-white">
                    {r}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 p-6 overflow-y-auto">
          {tab === 'command' && <CommandCentre onNavigate={setTab} health={health} />}
          {tab === 'complaints' && <ComplaintExplorer />}
          {tab === 'social' && (
            <SocialIdentityExplorer
              onOpenGraph={(q) => {
                setGraphQuery(q);
                setTab('graph');
              }}
            />
          )}
          {tab === 'graph' && <FraudIntelligenceGraph initialQuery={graphQuery} />}
          {tab === 'evidence' && <EvidenceVault />}
          {tab === 'reports' && <InvestigationReports />}
          {tab === 'monitoring' && <MonitoringAlerts />}
          {tab === 'admin' && <AdminConfig />}
        </main>
      </div>
    </div>
  );
}
