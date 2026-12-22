import { Role } from './types';

let currentActor = {
  name: 'Officer A. Verma',
  role: 'Senior Investigator' as Role,
};

export function setActorContext(name: string, role: Role) {
  currentActor = { name, role };
}

export function getActorContext() {
  return currentActor;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'X-Actor-Name': currentActor.name,
    'X-Actor-Role': currentActor.role,
    ...(options.headers as Record<string, string> | undefined),
  };
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  const res = await fetch(path, { ...options, headers });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      msg = data.detail || msg;
    } catch {
      msg = (await res.text()) || msg;
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<any>('/api/health'),
  setMode: (offline_mode: boolean) =>
    request<any>('/api/system/mode', { method: 'POST', body: JSON.stringify({ offline_mode }) }),
  dashboard: () => request<any>('/api/dashboard'),
  complaints: (q = '', cluster = 'ALL') =>
    request<any[]>(`/api/complaints?q=${encodeURIComponent(q)}&cluster_id=${encodeURIComponent(cluster)}`),
  uploadComplaints: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return request<any>('/api/complaints/upload', { method: 'POST', body: fd });
  },
  importDisclosure: (payload: any) =>
    request<any>('/api/complaints/disclosure', { method: 'POST', body: JSON.stringify(payload) }),
  runAgents: (complaint_id?: string) =>
    request<any>('/api/agents/run', { method: 'POST', body: JSON.stringify({ complaint_id }) }),
  websites: (params: { risk?: string; verification?: string; status?: string; q?: string } = {}) => {
    const qs = new URLSearchParams();
    if (params.risk) qs.set('risk_level', params.risk);
    if (params.verification) qs.set('verification', params.verification);
    if (params.status) qs.set('domain_status', params.status);
    if (params.q) qs.set('q', params.q);
    return request<any[]>(`/api/websites?${qs.toString()}`);
  },
  verifyWebsite: (id: string, payload: any) =>
    request<any>(`/api/websites/${id}/verify`, { method: 'POST', body: JSON.stringify(payload) }),
  socialProfiles: () => request<any[]>('/api/social-profiles'),
  graph: (params: { cluster?: string; rel_type?: string; min_confidence?: number; q?: string } = {}) => {
    const qs = new URLSearchParams();
    if (params.cluster) qs.set('cluster_id', params.cluster);
    if (params.rel_type) qs.set('rel_type', params.rel_type);
    if (params.min_confidence) qs.set('min_confidence', String(params.min_confidence));
    if (params.q) qs.set('q', params.q);
    return request<any>(`/api/graph?${qs.toString()}`);
  },
  shortestPath: (source: string, target: string) =>
    request<any>(`/api/graph/shortest-path?source=${encodeURIComponent(source)}&target=${encodeURIComponent(target)}`),
  verifyRelationship: (id: string, payload: any) =>
    request<any>(`/api/relationships/${id}/verify`, { method: 'POST', body: JSON.stringify(payload) }),
  evidence: () => request<any[]>('/api/evidence'),
  verifyEvidence: (id: string) => request<any>(`/api/evidence/${id}/verify`, { method: 'POST' }),
  tamperDemo: (id: string) => request<any>(`/api/evidence/${id}/tamper-demo`, { method: 'POST' }),
  custody: (id: string) => request<any[]>(`/api/evidence/${id}/custody`),
  decodeQr: (file: File, caseRef = '') => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('case_ref', caseRef);
    return request<any>('/api/evidence/decode-qr', { method: 'POST', body: fd });
  },
  consolidated: () => request<any[]>('/api/reports/consolidated'),
  notices: () => request<any[]>('/api/notices'),
  createNotice: (payload: any) =>
    request<any>('/api/notices', { method: 'POST', body: JSON.stringify(payload) }),
  approveNotice: (id: string, payload: any) =>
    request<any>(`/api/notices/${id}/approve`, { method: 'POST', body: JSON.stringify(payload) }),
  monitoring: () => request<any>('/api/monitoring'),
  runMonitoring: (payload: { website_id?: string; simulate_drift?: boolean }) =>
    request<any>('/api/monitoring/run', { method: 'POST', body: JSON.stringify(payload) }),
  ackAlert: (id: string) => request<any>(`/api/monitoring/alerts/${id}/ack`, { method: 'POST' }),
  config: () => request<any>('/api/config'),
  createRule: (payload: any) =>
    request<any>('/api/config/rules', { method: 'POST', body: JSON.stringify(payload) }),
  updateRule: (id: string, payload: any) =>
    request<any>(`/api/config/rules/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  createCategory: (payload: any) =>
    request<any>('/api/config/categories', { method: 'POST', body: JSON.stringify(payload) }),
  createBlacklist: (payload: any) =>
    request<any>('/api/config/blacklists', { method: 'POST', body: JSON.stringify(payload) }),
  updateThresholds: (payload: any) =>
    request<any>('/api/config/thresholds', { method: 'POST', body: JSON.stringify(payload) }),
  auditLogs: () => request<any[]>('/api/audit-logs?limit=80'),
};
