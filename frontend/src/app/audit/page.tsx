"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, ShieldAlert, ShieldCheck } from "lucide-react";
import { api } from "@/lib/api";
import type { AuditEvent } from "@/lib/types";

export default function AuditPage() {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [verify, setVerify] = useState<{
    valid: boolean;
    total_events: number;
    broken_at_id: number | null;
    reason?: string;
    latest_hash?: string;
  } | null>(null);

  useEffect(() => {
    api.getAudit().then(setEvents).catch(() => {});
  }, []);

  const handleVerify = async () => {
    setVerify(await api.verifyAudit());
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            Tamper-Evident Audit Log
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Append-only SHA-256 hash-chained log recording document hashes, actions, and redaction counts — never raw contract text.
          </p>
        </div>
        <button
          onClick={handleVerify}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800"
        >
          <ShieldCheck className="h-4 w-4" /> Verify Chain Integrity
        </button>
      </div>

      {verify && (
        <div
          className={`flex items-center gap-3 rounded-xl border p-4 text-sm ${
            verify.valid
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-rose-200 bg-rose-50 text-rose-900"
          }`}
        >
          {verify.valid ? <CheckCircle2 className="h-5 w-5 text-emerald-600" /> : <ShieldAlert className="h-5 w-5 text-rose-600" />}
          <div>
            {verify.valid
              ? `Chain verified intact across ${verify.total_events} event(s). Latest hash: ${verify.latest_hash?.slice(0, 20)}…`
              : `Tamper detected at event #${verify.broken_at_id}: ${verify.reason}`}
          </div>
        </div>
      )}

      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-4 py-3">#</th>
              <th className="px-4 py-3">Timestamp (UTC)</th>
              <th className="px-4 py-3">Action</th>
              <th className="px-4 py-3">Mode</th>
              <th className="px-4 py-3">File SHA-256</th>
              <th className="px-4 py-3">Entry Hash</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {events.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                  No audit events yet. Run a contract review or PDF tool action to populate the chain.
                </td>
              </tr>
            ) : (
              events.map((ev) => (
                <tr key={ev.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-semibold text-slate-700">{ev.id}</td>
                  <td className="px-4 py-3 text-slate-600 whitespace-nowrap">{ev.timestamp.replace("T", " ").slice(0, 19)}</td>
                  <td className="px-4 py-3 font-semibold text-slate-900">{ev.action}</td>
                  <td className="px-4 py-3">
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">{ev.mode}</span>
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-500">{ev.file_sha256 ? `${ev.file_sha256.slice(0, 14)}…` : "—"}</td>
                  <td className="px-4 py-3 font-mono text-indigo-700">{ev.entry_hash.slice(0, 14)}…</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
