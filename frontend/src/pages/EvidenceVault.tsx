import React, { useEffect, useState } from 'react';
import {
  AlertOctagon,
  CheckCircle2,
  QrCode,
  RefreshCw,
  ShieldCheck,
  Upload,
} from 'lucide-react';
import { api } from '../api';
import { EvidenceArtifact } from '../types';
import { Badge, accessBasisTone, statusTone } from '../components/Badge';

export function EvidenceVault() {
  const [items, setItems] = useState<EvidenceArtifact[]>([]);
  const [selected, setSelected] = useState<EvidenceArtifact | null>(null);
  const [custody, setCustody] = useState<any[]>([]);
  const [verifyMsg, setVerifyMsg] = useState('');
  const [qrResult, setQrResult] = useState<any>(null);

  const load = async () => {
    const res = await api.evidence();
    setItems(res);
    if (selected) {
      const updated = res.find((x: EvidenceArtifact) => x.id === selected.id) || res[0];
      setSelected(updated || null);
      if (updated) api.custody(updated.id).then(setCustody);
    } else if (res.length > 0) {
      setSelected(res[0]);
      api.custody(res[0].id).then(setCustody);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const selectItem = (item: EvidenceArtifact) => {
    setSelected(item);
    setVerifyMsg('');
    api.custody(item.id).then(setCustody);
  };

  const handleVerify = async (id: string) => {
    const res = await api.verifyEvidence(id);
    setVerifyMsg(
      res.integrity_status === 'MATCH'
        ? `MATCH — Live SHA-256 equals recorded digest (${res.computed_hash.slice(0, 16)}...).`
        : `TAMPERED — HASH MISMATCH! Recorded: ${res.recorded_hash.slice(0, 12)}... vs Computed: ${res.computed_hash.slice(0, 12)}...`
    );
    await load();
  };

  const handleTamperDemo = async (id: string) => {
    const res = await api.tamperDemo(id);
    setVerifyMsg(res.message);
    await load();
  };

  const handleQrUpload = async (file: File) => {
    const res = await api.decodeQr(file, 'LIVE-DEMO');
    setQrResult(res.decode_result);
    setVerifyMsg(`QR stored as ${res.evidence.id} (SHA-256: ${res.evidence.sha256_hash.slice(0, 16)}...)`);
    await load();
  };

  return (
    <div className="space-y-5">
      {/* Passive QR Decoder Bar */}
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-amber-500/15 border border-amber-500/30 flex items-center justify-center">
            <QrCode className="w-5 h-5 text-amber-400" />
          </div>
          <div>
            <div className="text-sm font-semibold text-white">Passive QR-to-UPI Decoder (Read-Only)</div>
            <div className="text-xs text-slate-400">
              Extracts embedded <span className="font-mono text-amber-300">upi://pay?pa=...</span> payloads &amp; stores SHA-256 hashed image. Zero payment execution.
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <a
            href="/api/samples/sample_upi_qr.png"
            className="px-3 py-1.5 rounded-lg bg-navy-700 hover:bg-navy-600 text-xs text-slate-200"
          >
            Sample QR PNG
          </a>
          <label className="px-3.5 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-xs font-medium cursor-pointer flex items-center gap-1.5">
            <Upload className="w-3.5 h-3.5" /> Decode QR Image
            <input
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleQrUpload(f);
                e.target.value = '';
              }}
            />
          </label>
        </div>
      </div>

      {qrResult && (
        <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/30 px-4 py-3 text-xs text-emerald-200 flex flex-wrap items-center justify-between gap-2">
          <span>
            <strong>Decoded ({qrResult.method}):</strong> VPA <span className="font-mono text-white">{qrResult.vpa || 'N/A'}</span> • Beneficiary: <span className="font-mono">{qrResult.beneficiary_name || 'Unidentified'}</span> • Amount: <span className="font-mono">{qrResult.amount || 'Open'}</span>
          </span>
          <Badge tone={qrResult.beneficiary_verified ? 'emerald' : 'rose'}>
            {qrResult.beneficiary_verified ? 'Merchant Verified' : 'Unverified Beneficiary'}
          </Badge>
        </div>
      )}

      {verifyMsg && (
        <div
          className={`rounded-xl px-4 py-3 text-xs flex items-center gap-2 border ${
            verifyMsg.startsWith('TAMPERED')
              ? 'bg-rose-500/15 border-rose-500/40 text-rose-200'
              : 'bg-sky-500/10 border-sky-500/30 text-sky-200'
          }`}
        >
          {verifyMsg.startsWith('TAMPERED') ? (
            <AlertOctagon className="w-4 h-4 text-rose-400 shrink-0" />
          ) : (
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
          )}
          <span className="font-medium">{verifyMsg}</span>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Artifact Table */}
        <div className="xl:col-span-6 glass-panel rounded-2xl overflow-hidden">
          <div className="p-4 border-b border-navy-700 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Tamper-Evident Evidence Store ({items.length})</h3>
            <button onClick={load} className="p-1.5 rounded-lg bg-navy-800 hover:bg-navy-700 text-slate-300">
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          </div>
          <div className="max-h-[560px] overflow-y-auto divide-y divide-navy-700/70">
            {items.map((ev) => {
              const active = selected?.id === ev.id;
              return (
                <button
                  key={ev.id}
                  onClick={() => selectItem(ev)}
                  className={`w-full text-left px-4 py-3 transition ${active ? 'bg-sky-500/12' : 'hover:bg-navy-800/60'}`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-white">{ev.id}</span>
                    <div className="flex items-center gap-1.5">
                      <Badge tone={accessBasisTone(ev.access_basis)}>{ev.access_basis}</Badge>
                      <Badge tone={statusTone(ev.last_integrity_status)}>{ev.last_integrity_status}</Badge>
                    </div>
                  </div>
                  <div className="text-xs text-slate-200 mt-1 truncate">{ev.title}</div>
                  <div className="text-[10px] font-mono text-slate-400 mt-1 truncate">
                    SHA-256: {ev.sha256_hash.slice(0, 32)}...
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Inspector + Chain of Custody */}
        <div className="xl:col-span-6 glass-panel rounded-2xl p-5 space-y-4">
          {!selected ? (
            <div className="text-sm text-slate-400 py-12 text-center">Select an artifact to inspect integrity.</div>
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="font-mono text-base font-bold text-white">{selected.id}</div>
                  <div className="text-xs text-slate-300 mt-0.5">{selected.title}</div>
                  <div className="text-[11px] text-slate-400 mt-0.5">
                    {selected.artifact_type} • {selected.captured_at} • {selected.source_method}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleVerify(selected.id)}
                    className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium flex items-center gap-1.5"
                  >
                    <ShieldCheck className="w-3.5 h-3.5" /> Verify SHA-256
                  </button>
                  <button
                    onClick={() => handleTamperDemo(selected.id)}
                    className="px-3 py-1.5 rounded-lg bg-rose-600/20 hover:bg-rose-600/35 border border-rose-500/40 text-rose-200 text-xs font-medium"
                  >
                    {selected.is_tampered_demo ? 'Restore Demo' : 'Simulate Tamper'}
                  </button>
                </div>
              </div>

              {selected.mime_type.startsWith('image/') && (
                <div className="rounded-xl overflow-hidden border border-navy-600 bg-navy-950">
                  <img
                    src={selected.download_url}
                    alt={selected.title}
                    className="w-full max-h-64 object-contain"
                  />
                </div>
              )}

              <div className="rounded-xl bg-navy-900 border border-navy-700 p-3 space-y-1 text-[11px] font-mono">
                <div className="text-slate-400">Recorded SHA-256 Digest:</div>
                <div className="text-emerald-300 break-all">{selected.sha256_hash}</div>
                {selected.perceptual_hash && (
                  <div className="text-slate-400 pt-1">
                    Perceptual Hash (dHash): <span className="text-sky-300">{selected.perceptual_hash}</span>
                  </div>
                )}
              </div>

              <div className="space-y-2">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Append-Only Chain of Custody ({custody.length})
                </div>
                <div className="max-h-44 overflow-y-auto space-y-1.5">
                  {custody.map((c) => (
                    <div key={c.id} className="rounded-lg bg-navy-800/80 border border-navy-700 px-3 py-2 text-[11px] flex items-center justify-between gap-2">
                      <div>
                        <span className="font-semibold text-white">{c.event_type}</span>
                        <span className="text-slate-400 ml-2">{c.actor} ({c.role})</span>
                        <div className="text-slate-400 mt-0.5">{c.details}</div>
                      </div>
                      <Badge tone={statusTone(c.integrity_status)}>{c.integrity_status}</Badge>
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
