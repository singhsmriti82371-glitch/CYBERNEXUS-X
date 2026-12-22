import React, { useEffect, useState } from 'react';
import { AtSign, Lock, ShieldAlert, Users } from 'lucide-react';
import { api } from '../api';
import { SocialProfile } from '../types';
import { Badge, accessBasisTone } from '../components/Badge';

export function SocialIdentityExplorer({ onOpenGraph }: { onOpenGraph: (q: string) => void }) {
  const [profiles, setProfiles] = useState<SocialProfile[]>([]);
  const [platform, setPlatform] = useState('ALL');

  useEffect(() => {
    api.socialProfiles().then(setProfiles);
  }, []);

  const filtered = profiles.filter((p) => platform === 'ALL' || p.platform === platform);

  return (
    <div className="space-y-5">
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 text-xs text-indigo-200">
          <ShieldAlert className="w-4 h-4 text-indigo-400 shrink-0" />
          <span>
            <strong>Permitted Public Scope Only:</strong> No private accounts, DMs, or unauthorised follower lists are scraped. Associations do not prove common ownership.
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          {['ALL', 'Instagram', 'Telegram', 'Facebook', 'WhatsApp'].map((p) => (
            <button
              key={p}
              onClick={() => setPlatform(p)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                platform === p
                  ? 'bg-sky-600 text-white'
                  : 'bg-navy-800 text-slate-300 hover:bg-navy-700 border border-navy-600'
              }`}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {filtered.map((p) => (
          <div key={p.id} className="glass-panel rounded-2xl p-5 flex flex-col justify-between gap-4 hover:border-sky-500/40 transition">
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-xl bg-sky-500/15 border border-sky-500/30 flex items-center justify-center">
                    {p.availability_status.toLowerCase().includes('private') ? (
                      <Lock className="w-4 h-4 text-amber-400" />
                    ) : (
                      <AtSign className="w-4 h-4 text-sky-400" />
                    )}
                  </div>
                  <div>
                    <div className="text-sm font-mono font-bold text-white">{p.handle}</div>
                    <div className="text-[11px] text-slate-400">{p.platform} • {p.cluster_id || 'Unclustered'}</div>
                  </div>
                </div>
                <Badge tone={accessBasisTone(p.access_basis)}>{p.access_basis}</Badge>
              </div>

              <div className="text-xs text-slate-300 leading-relaxed bg-navy-900/70 border border-navy-700 rounded-xl p-3">
                {p.bio_public}
              </div>

              <div className="space-y-1.5">
                <div className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">Linked Domains / URLs</div>
                <div className="flex flex-wrap gap-1.5">
                  {p.linked_urls.length > 0 ? (
                    p.linked_urls.map((u) => (
                      <Badge key={u} tone="sky" className="font-mono">{u}</Badge>
                    ))
                  ) : (
                    <span className="text-xs text-slate-500 italic">None recorded</span>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
                <Users className="w-3.5 h-3.5 text-slate-500" />
                <span>Complaints: <span className="font-mono text-slate-200">{p.complaint_ids.join(', ')}</span></span>
              </div>
            </div>

            <div className="pt-3 border-t border-navy-700 flex items-center justify-between gap-2">
              <span className="text-[11px] text-slate-400 truncate">{p.availability_status}</span>
              <button
                onClick={() => onOpenGraph(p.handle)}
                className="px-2.5 py-1 rounded-lg bg-navy-700 hover:bg-sky-600/30 border border-navy-600 hover:border-sky-500/40 text-xs text-sky-300 font-medium transition shrink-0"
              >
                Explore in Graph →
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
