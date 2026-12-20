"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Download, Lock, Trash2, XCircle } from "lucide-react";
import { API_BASE, api } from "@/lib/api";
import type { HealthInfo, VaultItem } from "@/lib/types";

export default function SettingsPage() {
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [vault, setVault] = useState<VaultItem[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    const [h, v] = await Promise.all([api.health(), api.getVault()]);
    setHealth(h);
    setVault(v);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const handleShredItem = async (id: string) => {
    await api.deleteVaultItem(id);
    setMsg("Encrypted vault item overwritten and shredded.");
    await load();
  };

  const handleShredAll = async () => {
    const res = await api.shredAllVault();
    setMsg(`Shredded ${res.shredded_count} encrypted vault file(s).`);
    await load();
  };

  const Row = ({ label, ok, detail }: { label: string; ok: boolean; detail?: string }) => (
    <div className="flex items-center justify-between border-b border-slate-100 py-2.5 text-sm last:border-b-0">
      <span className="text-slate-700">{label}</span>
      <div className="flex items-center gap-2">
        {detail && <span className="text-xs text-slate-500">{detail}</span>}
        {ok ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 border border-emerald-200">
            <CheckCircle2 className="h-3 w-3" /> Ready
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-700 border border-rose-200">
            <XCircle className="h-3 w-3" /> Missing
          </span>
        )}
      </div>
    </div>
  );

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          Security &amp; Encrypted Vault
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Inspect local security controls, engine diagnostics, and optionally stored AES-256-GCM encrypted files.
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {msg}
        </div>
      )}

      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <h2 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-500">
          Security &amp; Runtime Diagnostics
        </h2>
        {health && (
          <div>
            <Row label="PyMuPDF (True Redact / PDF Engine)" ok={health.pymupdf} />
            <Row label="python-docx (DOCX Extract/Export)" ok={health.python_docx} />
            <Row label="ReportLab (Text/MD/DOCX → PDF)" ok={health.reportlab} />
            <Row label="Pillow (Image → PDF)" ok={health.pillow} />
            <Row label="AES-256-GCM Vault Key" ok={health.cryptography} detail={health.vault_key_persistent ? "Persistent (.env)" : "Session-only"} />
            <Row label="Gemini API Key" ok={health.gemini_configured} detail={health.gemini_configured ? `${health.gemini_model} (Free Tier notice applies)` : "Local-Only mode active"} />
            <p className="pt-3 text-xs text-slate-500">
              Max upload: {health.max_upload_mb} MB • Max PDF pages: {health.max_pdf_pages} • Default Zero-Retention: {health.ephemeral_default ? "ON" : "OFF"}
            </p>
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <Lock className="h-4 w-4 text-indigo-700" /> Encrypted Local Vault ({vault.length})
            </h2>
            <p className="text-xs text-slate-500">
              Only documents where you explicitly ticked &ldquo;Save encrypted copy&rdquo; are stored here (AES-256-GCM).
            </p>
          </div>
          {vault.length > 0 && (
            <button
              onClick={handleShredAll}
              className="inline-flex items-center gap-1.5 rounded-lg bg-rose-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-rose-800"
            >
              <Trash2 className="h-3.5 w-3.5" /> Shred All Vault Files
            </button>
          )}
        </div>

        {vault.length === 0 ? (
          <p className="mt-4 rounded-xl bg-slate-50 px-4 py-6 text-center text-xs text-slate-500 border border-slate-100">
            Vault is empty — zero confidential contracts stored on disk.
          </p>
        ) : (
          <ul className="mt-4 divide-y divide-slate-100 rounded-xl border border-slate-200">
            {vault.map((v) => (
              <li key={v.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
                <div>
                  <div className="font-semibold text-slate-900">{v.filename}</div>
                  <div className="font-mono text-[11px] text-slate-500">
                    {(v.size_bytes / 1024).toFixed(1)} KB • SHA-256 {v.sha256.slice(0, 16)}… • AES-256-GCM
                  </div>
                </div>
                <div className="flex gap-2">
                  <a
                    href={`${API_BASE}/api/vault/${v.id}/download`}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Download className="h-3.5 w-3.5" /> Decrypt &amp; Download
                  </a>
                  <button
                    onClick={() => handleShredItem(v.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Shred
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
