"use client";

import React, { useEffect, useState } from "react";
import { Copy, Download, Plus, Trash2 } from "lucide-react";
import { api, triggerBlobDownload } from "@/lib/api";
import type { Playbook } from "@/lib/types";

export default function PlaybooksPage() {
  const [playbooks, setPlaybooks] = useState<Playbook[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    const list = await api.getPlaybooks();
    setPlaybooks(list);
    if (list.length && !selectedId) setSelectedId(list[0].id);
  };

  useEffect(() => {
    load().catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selected = playbooks.find((p) => p.id === selectedId) || playbooks[0];

  const handleDuplicate = async () => {
    if (!selected) return;
    const created = await api.createPlaybook({
      name: `${selected.name} (Custom)`,
      description: selected.description,
      jurisdiction: selected.jurisdiction,
      rules: selected.rules,
    });
    setMsg(`Created custom playbook "${created.name}".`);
    await load();
    setSelectedId(created.id);
  };

  const handleDelete = async (id: string) => {
    await api.deletePlaybook(id);
    setMsg("Deleted custom playbook.");
    setSelectedId(null);
    await load();
  };

  const handleExport = () => {
    if (!selected) return;
    const blob = new Blob([JSON.stringify(selected, null, 2)], { type: "application/json" });
    triggerBlobDownload(blob, `${selected.id}_playbook.json`);
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          Policy Playbooks
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Deterministic policy-as-code rules evaluated locally after clause extraction — zero LLM verdict authority.
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {msg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-2">
          {playbooks.map((pb) => (
            <button
              key={pb.id}
              onClick={() => setSelectedId(pb.id)}
              className={`w-full rounded-xl border p-4 text-left transition ${
                selected?.id === pb.id
                  ? "border-indigo-300 bg-indigo-50/70"
                  : "border-slate-200 bg-white hover:bg-slate-50"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-bold text-slate-900">{pb.name}</span>
                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                  {pb.is_builtin ? "Built-in" : "Custom"}
                </span>
              </div>
              <div className="mt-1 text-xs text-slate-500">{pb.jurisdiction} • {pb.rules.length} rules</div>
            </button>
          ))}
        </div>

        {selected && (
          <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 lg:col-span-2">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-bold text-slate-900">{selected.name}</h2>
                <p className="mt-1 text-sm text-slate-600">{selected.description}</p>
              </div>
              <div className="flex gap-2">
                <button onClick={handleDuplicate} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50">
                  <Copy className="h-3.5 w-3.5" /> Duplicate
                </button>
                <button onClick={handleExport} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50">
                  <Download className="h-3.5 w-3.5" /> Export JSON
                </button>
                {!selected.is_builtin && (
                  <button onClick={() => handleDelete(selected.id)} className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100">
                    <Trash2 className="h-3.5 w-3.5" /> Delete
                  </button>
                )}
              </div>
            </div>

            <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
              {selected.rules.map((r) => (
                <div key={r.clause_key} className="p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-bold text-slate-900">{r.label}</span>
                      <code className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600">{r.clause_key}</code>
                    </div>
                    <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                      r.severity_on_fail === "BLOCKER" ? "bg-rose-100 text-rose-700" : "bg-amber-100 text-amber-800"
                    }`}>
                      {r.rule_type === "require_true" ? "Required" : r.rule_type === "max_number" ? `≤ ${r.threshold}` : `≥ ${r.threshold}`} • {r.severity_on_fail}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-500">
                    Redline: &ldquo;{r.redline_template}&rdquo;
                  </p>
                </div>
              ))}
            </div>

            <p className="flex items-center gap-1.5 text-xs text-slate-500">
              <Plus className="h-3.5 w-3.5" /> Duplicate any built-in playbook to customize or export policy-as-code JSON for legal review.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
