"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clipboard,
  ClipboardCheck,
  Eye,
  FileText,
  GitCompareArrows,
  Loader2,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Upload,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import type {
  Playbook,
  ProcessingMode,
  RedactPreviewResponse,
  ReviewResponse,
} from "@/lib/types";

const MODE_OPTIONS: {
  id: ProcessingMode;
  title: string;
  desc: string;
  badge: string;
  tone: string;
}[] = [
  {
    id: "local_only",
    title: "Local-Only (Air-Gapped)",
    desc: "Deterministic regex + policy rules on this PC. Zero outbound calls.",
    badge: "0 bytes leave PC",
    tone: "border-emerald-300 bg-emerald-50 text-emerald-900",
  },
  {
    id: "redacted_cloud",
    title: "Redacted Cloud AI",
    desc: "Masks emails, IDs, phones, bank accounts & custom keywords before Gemini.",
    badge: "Recommended",
    tone: "border-indigo-300 bg-indigo-50 text-indigo-900",
  },
  {
    id: "direct_cloud",
    title: "Direct Cloud AI",
    desc: "Sends unmasked text to Gemini. Only use with Paid API / Vertex AI.",
    badge: "Warning",
    tone: "border-amber-300 bg-amber-50 text-amber-900",
  },
];

export default function ContractReviewPage() {
  const [playbooks, setPlaybooks] = useState<Playbook[]>([]);
  const [playbookId, setPlaybookId] = useState("corporate_msa");
  const [mode, setMode] = useState<ProcessingMode>("redacted_cloud");
  const [file, setFile] = useState<File | null>(null);
  const [fileV2, setFileV2] = useState<File | null>(null);
  const [customKeywords, setCustomKeywords] = useState("");
  const [redactAmounts, setRedactAmounts] = useState(false);
  const [saveToVault, setSaveToVault] = useState(false);
  const [loading, setLoading] = useState(false);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<RedactPreviewResponse | null>(null);
  const [result, setResult] = useState<ReviewResponse | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [geminiReady, setGeminiReady] = useState<boolean>(true);

  useEffect(() => {
    api.getPlaybooks().then((pbs) => {
      setPlaybooks(pbs);
      if (pbs.length && !pbs.some((p) => p.id === playbookId)) {
        setPlaybookId(pbs[0].id);
      }
    }).catch(() => {});
    api.health().then((h) => setGeminiReady(h.gemini_configured)).catch(() => {});
  }, [playbookId]);

  const copyText = async (key: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 1500);
  };

  const handlePreviewRedaction = async () => {
    if (!file) return;
    setError(null);
    setPreviewLoading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("custom_keywords", customKeywords);
      form.append("redact_amounts", String(redactAmounts));
      setPreview(await api.redactPreview(form));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate redaction preview.");
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Upload a contract PDF or DOCX first.");
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      if (fileV2) form.append("file_v2", fileV2);
      form.append("playbook_id", playbookId);
      form.append("mode", mode);
      form.append("custom_keywords", customKeywords);
      form.append("redact_amounts", String(redactAmounts));
      form.append("save_to_vault", String(saveToVault));
      const data = await api.analyzeContract(form);
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis failed.");
    } finally {
      setLoading(false);
    }
  };

  const riskBadge = (score: number) => {
    if (score >= 55) return { label: "High Risk", cls: "bg-rose-100 text-rose-800 border-rose-200" };
    if (score >= 25) return { label: "Moderate Risk", cls: "bg-amber-100 text-amber-800 border-amber-200" };
    return { label: "Low Risk", cls: "bg-emerald-100 text-emerald-800 border-emerald-200" };
  };

  const statusPill = (status: string) => {
    switch (status) {
      case "BLOCKER":
        return "bg-rose-50 text-rose-700 border-rose-200";
      case "WARN":
        return "bg-amber-50 text-amber-800 border-amber-200";
      case "PASS":
        return "bg-emerald-50 text-emerald-700 border-emerald-200";
      default:
        return "bg-slate-100 text-slate-700 border-slate-200";
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            Pre-Legal Contract Review
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Check vendor agreements against your company playbook with page-level quotes, redlines, and confidential PII masking.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
          <Lock className="h-3.5 w-3.5" />
          {saveToVault ? "AES-256 Vault Save" : "Ephemeral Zero-Retention"}
        </span>
      </div>

      {mode === "direct_cloud" && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <strong>Confidentiality Warning:</strong> Direct Cloud AI sends unmasked contract text to Google Gemini.
            Free-tier Gemini API keys permit data use for product improvement — use <strong>Redacted Cloud AI</strong>,{" "}
            <strong>Local-Only Mode</strong>, or a <strong>Paid / Vertex AI</strong> endpoint for real confidential agreements.
          </div>
        </div>
      )}

      {!geminiReady && mode !== "local_only" && (
        <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700">
          <ShieldCheck className="h-4 w-4 text-indigo-600" />
          <span>No <code>GEMINI_API_KEY</code> detected — ClauseGuard will automatically run in offline deterministic mode.</span>
        </div>
      )}

      <form onSubmit={handleAnalyze} className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs sm:p-6">
        {/* Data Handling Mode */}
        <div>
          <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-500">
            Data-Handling Mode
          </label>
          <div className="grid gap-3 sm:grid-cols-3">
            {MODE_OPTIONS.map((opt) => {
              const selected = mode === opt.id;
              return (
                <button
                  type="button"
                  key={opt.id}
                  onClick={() => setMode(opt.id)}
                  className={`rounded-xl border p-3.5 text-left transition ${
                    selected
                      ? `${opt.tone} ring-2 ring-indigo-600/20`
                      : "border-slate-200 bg-slate-50/50 text-slate-700 hover:bg-slate-100/70"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold">{opt.title}</span>
                    <span className="rounded-full bg-white/80 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide">
                      {opt.badge}
                    </span>
                  </div>
                  <p className="mt-1 text-xs opacity-85">{opt.desc}</p>
                </button>
              );
            })}
          </div>
        </div>

        {/* Uploads */}
        <div className="grid gap-4 md:grid-cols-2">
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50/60 px-4 py-6 text-center transition hover:border-indigo-400 hover:bg-indigo-50/30">
            <Upload className="h-6 w-6 text-indigo-600" />
            <span className="mt-2 text-sm font-semibold text-slate-900">
              {file ? file.name : "Upload Contract (v1) — PDF or DOCX"}
            </span>
            <span className="mt-0.5 text-xs text-slate-500">
              {file ? `${(file.size / 1024).toFixed(1)} KB • Magic-byte validated` : "Max 50 MB / 200 pages"}
            </span>
            <input
              type="file"
              accept=".pdf,.docx"
              className="hidden"
              onChange={(e) => {
                setFile(e.target.files?.[0] || null);
                setPreview(null);
              }}
            />
          </label>

          <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-200 bg-slate-50/40 px-4 py-6 text-center transition hover:border-indigo-300 hover:bg-indigo-50/20">
            <GitCompareArrows className="h-6 w-6 text-slate-400" />
            <span className="mt-2 text-sm font-medium text-slate-800">
              {fileV2 ? fileV2.name : "Optional: Upload Revised Draft (v2)"}
            </span>
            <span className="mt-0.5 text-xs text-slate-500">
              Compares textual diff &amp; tracks resolved/new blockers
            </span>
            <input
              type="file"
              accept=".pdf,.docx"
              className="hidden"
              onChange={(e) => setFileV2(e.target.files?.[0] || null)}
            />
          </label>
        </div>

        {/* Playbook + Redaction Keywords */}
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-500">
              Company Playbook
            </label>
            <select
              value={playbookId}
              onChange={(e) => setPlaybookId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
            >
              {playbooks.map((pb) => (
                <option key={pb.id} value={pb.id}>
                  {pb.name} ({pb.jurisdiction})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-500">
              Custom Entities to Mask (comma-separated)
            </label>
            <input
              type="text"
              value={customKeywords}
              onChange={(e) => setCustomKeywords(e.target.value)}
              placeholder="e.g. Acme Sdn Bhd, Project Falcon, Dato' Ali"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-slate-100 pt-4">
          <div className="flex flex-wrap gap-5 text-sm text-slate-700">
            <label className="flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={redactAmounts}
                onChange={(e) => setRedactAmounts(e.target.checked)}
                className="h-4 w-4 accent-indigo-700"
              />
              Also mask RM/USD amounts
            </label>
            <label className="flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={saveToVault}
                onChange={(e) => setSaveToVault(e.target.checked)}
                className="h-4 w-4 accent-indigo-700"
              />
              Save encrypted copy in local Vault (AES-256-GCM)
            </label>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <button
              type="button"
              onClick={handlePreviewRedaction}
              disabled={!file || previewLoading}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
            >
              {previewLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Eye className="h-4 w-4" />}
              Preview Redaction
            </button>
            <button
              type="submit"
              disabled={!file || loading}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-800 disabled:opacity-50"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
              {loading ? "Analyzing…" : "Run Policy Review"}
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {error}
          </div>
        )}
      </form>

      {/* Redaction Preview Modal */}
      {preview && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs">
          <div className="flex max-h-[85vh] w-full max-w-3xl flex-col rounded-2xl border border-slate-200 bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Outbound Redaction Preview — {preview.filename}
                </h2>
                <p className="text-xs text-slate-500">
                  {preview.total_redactions} sensitive item(s) masked locally • SHA-256: {preview.sha256.slice(0, 16)}…
                </p>
              </div>
              <button
                onClick={() => setPreview(null)}
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex flex-wrap gap-2 border-b border-slate-100 bg-slate-50 px-5 py-2.5">
              {Object.entries(preview.redaction_counts).length === 0 ? (
                <span className="text-xs text-slate-500">No PII patterns detected (add custom company names above to mask them).</span>
              ) : (
                Object.entries(preview.redaction_counts).map(([k, v]) => (
                  <span key={k} className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-800">
                    {k}: {v}
                  </span>
                ))
              )}
            </div>
            <pre className="flex-1 overflow-auto bg-slate-950 p-5 text-xs leading-relaxed text-slate-100 whitespace-pre-wrap">
              {preview.masked_preview}
              {preview.truncated ? "\n\n…(preview truncated)" : ""}
            </pre>
          </div>
        </div>
      )}

      {/* Results Dashboard */}
      {result && (
        <div className="space-y-6">
          {result.analysis.prompt_injection_signals.length > 0 && (
            <div className="flex items-start gap-3 rounded-xl border border-rose-300 bg-rose-50 p-4 text-sm text-rose-900">
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
              <div>
                <strong>Potential Prompt Injection Detected &amp; Neutralized:</strong>
                <ul className="mt-1 list-disc pl-5 text-xs">
                  {result.analysis.prompt_injection_signals.map((sig, i) => (
                    <li key={i}>{sig}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {/* Scorecard */}
          <div className="grid gap-4 md:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Overall Risk Score
              </div>
              <div className="mt-2 flex items-baseline gap-2.5">
                <span className="text-3xl font-extrabold text-slate-900">
                  {result.analysis.risk_score}
                </span>
                <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${riskBadge(result.analysis.risk_score).cls}`}>
                  {riskBadge(result.analysis.risk_score).label}
                </span>
              </div>
              <p className="mt-2 text-xs text-slate-500">Engine: {result.analysis.engine}</p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Policy Checkpoints
              </div>
              <div className="mt-3 flex items-center gap-3 text-sm font-bold">
                <span className="text-rose-700">{result.analysis.blocker_count} Blocker</span>
                <span className="text-amber-700">{result.analysis.warn_count} Warn</span>
                <span className="text-emerald-700">{result.analysis.pass_count} Pass</span>
              </div>
              <p className="mt-2 text-xs text-slate-500">{result.playbook.name}</p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Cancel Deadline
              </div>
              <div className="mt-2 text-lg font-bold text-slate-900">
                {result.analysis.last_safe_cancel_date || "Not determinable"}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                {result.analysis.effective_date ? `Eff. ${result.analysis.effective_date}` : "No effective date"}
                {result.analysis.initial_term_months ? ` • ${result.analysis.initial_term_months} mo term` : ""}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Privacy Posture
              </div>
              <div className="mt-2 text-lg font-bold text-slate-900">
                {result.redaction_summary.applied_before_cloud
                  ? `${result.redaction_summary.total} Masked`
                  : result.mode === "local_only"
                    ? "Air-Gapped"
                    : "Unmasked"}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                {result.ephemeral_zero_retention ? "Raw file wiped from disk" : "Saved in AES-256 Vault"}
              </p>
            </div>
          </div>

          {/* Executive Summary */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
              <FileText className="h-4 w-4" /> Executive Summary • {result.filename}
            </div>
            <p className="mt-2 text-sm leading-relaxed text-slate-700">
              {result.analysis.executive_summary}
            </p>
          </div>

          {/* Clause Findings */}
          <div className="space-y-3">
            <h2 className="text-lg font-bold text-slate-900">Playbook Findings &amp; Redlines</h2>
            {result.analysis.findings.map((f) => (
              <div key={f.clause_key} className="rounded-2xl border border-slate-200 bg-white p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <span className={`rounded-full border px-2.5 py-0.5 text-xs font-bold ${statusPill(f.status)}`}>
                      {f.status}
                    </span>
                    <h3 className="text-sm font-bold text-slate-900">{f.label}</h3>
                  </div>
                  <div className="text-xs text-slate-500">
                    Policy: <strong className="text-slate-700">{f.threshold_display}</strong>
                    {f.page ? ` • Page ${f.page}` : ""}
                  </div>
                </div>
                <p className="mt-2 text-sm text-slate-700">{f.explanation}</p>
                {f.quote && (
                  <blockquote className="mt-2.5 rounded-lg border-l-4 border-slate-300 bg-slate-50 px-3.5 py-2 text-xs italic text-slate-600">
                    &ldquo;{f.quote}&rdquo;
                  </blockquote>
                )}
                {f.redline && (
                  <div className="mt-3 flex flex-wrap items-start justify-between gap-3 rounded-lg border border-indigo-200 bg-indigo-50/60 p-3">
                    <div className="text-xs text-indigo-950">
                      <span className="font-bold uppercase tracking-wide text-indigo-700">Proposed Redline:</span>{" "}
                      {f.redline}
                    </div>
                    <button
                      onClick={() => copyText(f.clause_key, f.redline)}
                      className="inline-flex shrink-0 items-center gap-1 rounded-md border border-indigo-200 bg-white px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
                    >
                      {copiedKey === f.clause_key ? <ClipboardCheck className="h-3.5 w-3.5" /> : <Clipboard className="h-3.5 w-3.5" />}
                      {copiedKey === f.clause_key ? "Copied" : "Copy"}
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* v1 vs v2 Diff */}
          {result.diff && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-bold text-slate-900">
                  Draft Comparison (v1 → v2)
                </h2>
                <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-0.5 text-xs font-semibold text-slate-700">
                  Risk {result.diff.v1_risk_score} → {result.diff.v2_risk_score} ({result.diff.delta_risk_score >= 0 ? "+" : ""}{result.diff.delta_risk_score})
                </span>
              </div>
              <div className="mt-3 flex flex-wrap gap-2 text-xs">
                {result.diff.resolved_issues.map((item) => (
                  <span key={item} className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 font-semibold text-emerald-700 border border-emerald-200">
                    <CheckCircle2 className="h-3 w-3" /> Resolved: {item}
                  </span>
                ))}
                {result.diff.new_issues.map((item) => (
                  <span key={item} className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-0.5 font-semibold text-rose-700 border border-rose-200">
                    <AlertTriangle className="h-3 w-3" /> New Risk: {item}
                  </span>
                ))}
              </div>
              {result.diff.unified_diff.length > 0 && (
                <pre className="mt-3 max-h-72 overflow-auto rounded-xl bg-slate-950 p-4 text-[11px] leading-relaxed text-slate-200">
                  {result.diff.unified_diff.join("\n")}
                </pre>
              )}
            </div>
          )}

          {/* Negotiation Email */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-bold text-slate-900">Ready-to-Send Negotiation Email</h2>
              <button
                onClick={() => copyText("email", result.analysis.negotiation_email)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                {copiedKey === "email" ? <ClipboardCheck className="h-3.5 w-3.5 text-emerald-600" /> : <Clipboard className="h-3.5 w-3.5" />}
                {copiedKey === "email" ? "Copied" : "Copy Email"}
              </button>
            </div>
            <pre className="mt-3 whitespace-pre-wrap rounded-xl bg-slate-50 p-4 text-xs leading-relaxed text-slate-800 border border-slate-200">
              {result.analysis.negotiation_email}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
