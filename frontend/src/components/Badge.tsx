import React from 'react';

type Tone = 'sky' | 'indigo' | 'emerald' | 'amber' | 'orange' | 'rose' | 'slate' | 'violet';

const TONE_MAP: Record<Tone, string> = {
  sky: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  indigo: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  emerald: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  amber: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  orange: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
  rose: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  slate: 'bg-slate-500/15 text-slate-300 border-slate-500/35',
  violet: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
};

export function Badge({
  children,
  tone = 'slate',
  className = '',
}: {
  children: React.ReactNode;
  tone?: Tone;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-medium rounded-md border whitespace-nowrap ${TONE_MAP[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

export function riskTone(level?: string): Tone {
  switch ((level || '').toLowerCase()) {
    case 'critical':
      return 'rose';
    case 'high':
      return 'orange';
    case 'medium':
      return 'amber';
    case 'low':
      return 'emerald';
    default:
      return 'slate';
  }
}

export function statusTone(status?: string): Tone {
  const s = (status || '').toLowerCase();
  if (s.includes('confirmed blacklisted') || s === 'blacklisted' || s === 'tampered' || s === 'rejected') return 'rose';
  if (s.includes('whitelisted') || s.includes('benign') || s === 'confirmed' || s === 'match' || s === 'approved') return 'emerald';
  if (s.includes('monitoring') || s === 'pending' || s === 'draft' || s.includes('further')) return 'amber';
  if (s.includes('reported') || s === 'suspected' || s === 'recommended') return 'orange';
  if (s.includes('actioned')) return 'indigo';
  if (s.includes('unavailable')) return 'slate';
  return 'sky';
}

export function accessBasisTone(basis?: string): Tone {
  switch (basis) {
    case 'AUTHORISED_DISCLOSURE':
      return 'indigo';
    case 'VICTIM_SUBMITTED':
      return 'violet';
    case 'PUBLIC_WEB':
      return 'sky';
    case 'AUTHORISED_FEED':
      return 'emerald';
    case 'EXTERNAL_UNAVAILABLE':
      return 'slate';
    default:
      return 'amber';
  }
}

export function relTypeMeta(relType: string): { label: string; color: string; dash?: string; tone: Tone } {
  switch (relType) {
    case 'SAME_PUBLIC_IDENTIFIER':
      return { label: 'Same Public ID', color: '#38bdf8', tone: 'sky' };
    case 'SHARED_INFRASTRUCTURE':
      return { label: 'Shared Infra', color: '#f97316', dash: '6 4', tone: 'orange' };
    case 'PUBLICLY_DOCUMENTED_INTERACTION':
      return { label: 'Publicly Linked', color: '#10b981', tone: 'emerald' };
    case 'SIMILARITY_BASED_ASSOCIATION':
      return { label: 'Similarity Assoc.', color: '#a855f7', dash: '2 4', tone: 'violet' };
    default:
      return { label: 'Unverified Lead', color: '#f59e0b', dash: '3 4', tone: 'amber' };
  }
}
